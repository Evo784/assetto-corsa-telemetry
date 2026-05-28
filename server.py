"""
Serveur AC_TELEMETRY.
Lit la mémoire d'AC toutes les 50ms et balance les données aux clients en WebSocket.
Deux endpoints : un WS direct sur 8765 (local), et un WS sous /ws sur 8080 (Ngrok ne tunneliae que du HTTP).
Sert aussi le frontend (HTML/JS/CSS).
"""
import asyncio
import os
import websockets
import json
from pathlib import Path
from sim_info import SimInfo
from aiohttp import web
from aiohttp.web import Response
from aiohttp.web_ws import WebSocketResponse
from dotenv import load_dotenv

# Charge les variables depuis .env (s'il existe), sinon valeurs par défaut
load_dotenv()

WS_PORT = int(os.getenv("WS_PORT", "8765"))
HTTP_PORT = int(os.getenv("HTTP_PORT", "8080"))
UPDATE_INTERVAL = float(os.getenv("UPDATE_INTERVAL", "0.05"))  # 50ms = ~20 FPS


class TelemetryServer:
    """Garde la liste des clients connectés + le SimInfo."""

    def __init__(self):
        self.sim_info = SimInfo()
        self.clients = set()

    async def register_client(self, websocket):
        self.clients.add(websocket)
        print(f"[OK]   Client connecté ({len(self.clients)} client(s))")

    async def unregister_client(self, websocket):
        self.clients.discard(websocket)
        print(f"[OUT]  Client déconnecté ({len(self.clients)} client(s))")

    async def broadcast_telemetry(self):
        # Boucle infinie : on lit AC et on push à tout le monde
        while True:
            try:
                data = self.sim_info.get_telemetry_data()

                # Si AC est pas là, on retente la mémoire partagée
                if not data["connected"]:
                    self.sim_info.reconnect()
                    data = self.sim_info.get_telemetry_data()

                message = json.dumps(data)

                if self.clients:
                    disconnected = set()
                    for client in self.clients:
                        try:
                            # Les 2 libs n'ont pas la même API d'envoi
                            if hasattr(client, 'send_str'):
                                await client.send_str(message)   # aiohttp
                            else:
                                await client.send(message)       # websockets
                        except (websockets.exceptions.ConnectionClosed, ConnectionResetError, OSError):
                            disconnected.add(client)

                    # On vire les morts en dehors de la boucle (pas modifier un set en itérant)
                    self.clients -= disconnected
                    if disconnected:
                        print(f"[INFO] {len(disconnected)} client(s) nettoyé(s)")

                await asyncio.sleep(UPDATE_INTERVAL)

            except Exception as e:
                # Si ça crash, on log et on reprend (pas envie que le serveur meure)
                print(f"[ERR]  Erreur lors de la diffusion: {e}")
                await asyncio.sleep(1)

    async def websocket_handler(self, websocket):
        # Handler pour le WS direct (port 8765)
        await self.register_client(websocket)
        try:
            await websocket.wait_closed()
        finally:
            await self.unregister_client(websocket)

    async def websocket_http_handler(self, request):
        # Handler pour le WS via HTTP (/ws sur 8080) — celui qui passe par Ngrok
        ws = WebSocketResponse()
        await ws.prepare(request)

        await self.register_client(ws)
        try:
            # On reste à l'écoute pour détecter la fermeture
            async for msg in ws:
                if msg.type == web.WSMsgType.ERROR:
                    print(f"[ERR]  WebSocket: {ws.exception()}")
                    break
                elif msg.type == web.WSMsgType.CLOSE:
                    break
        except Exception as e:
            print(f"[ERR]  WebSocket HTTP: {e}")
        finally:
            await self.unregister_client(ws)

        return ws

    def _serve_static_file(self, filename: str, content_type: str):
        # Petite factory pour éviter 3 fonctions quasi identiques (html, css, js)
        file_path = Path(__file__).parent / filename

        async def handler(request):
            if not file_path.exists():
                return Response(text=f"{filename} not found", status=404)
            content = file_path.read_text(encoding='utf-8')
            return Response(text=content, content_type=content_type)

        return handler


async def start_http_server(telemetry_server):
    app = web.Application()

    # Routes du frontend
    app.router.add_get('/', telemetry_server._serve_static_file('index.html', 'text/html'))
    app.router.add_get('/styles.css', telemetry_server._serve_static_file('styles.css', 'text/css'))
    app.router.add_get('/app.js', telemetry_server._serve_static_file('app.js', 'application/javascript'))

    # WS via HTTP (le seul que Ngrok peut tunneler)
    app.router.add_get('/ws', telemetry_server.websocket_http_handler)

    try:
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, '0.0.0.0', HTTP_PORT)
        await site.start()
        print(f"[OK]   Serveur HTTP démarré sur http://0.0.0.0:{HTTP_PORT}")
        print(f"[INFO] WebSocket HTTP: ws://localhost:{HTTP_PORT}/ws (compatible Ngrok)")
        print(f"[INFO] Test local: http://localhost:{HTTP_PORT}")
    except OSError as e:
        # Cas typique : un autre process traîne sur le port
        if "address already in use" in str(e).lower():
            print(f"[ERR]  Le port {HTTP_PORT} est déjà utilisé.")
            print(f"       Fermez le programme qui l'utilise, ou changez HTTP_PORT dans server.py.")
        else:
            print(f"[ERR]  Erreur lors du démarrage du serveur HTTP: {e}")
        raise


async def main():
    telemetry_server = TelemetryServer()

    print("=" * 60)
    print("AC_TELEMETRY - Serveur de telemetrie Assetto Corsa")
    print("=" * 60)
    print(f"WebSocket : ws://localhost:{WS_PORT}")
    print(f"HTTP      : http://localhost:{HTTP_PORT}")
    print("=" * 60)

    # Lance le HTTP (qui contient aussi le /ws pour Ngrok)
    await start_http_server(telemetry_server)

    # Et le WS dédié sur 8765 en parallèle (utile en local pur)
    async with websockets.serve(telemetry_server.websocket_handler, "0.0.0.0", WS_PORT):
        print(f"[OK]   Serveur WebSocket dédié démarré sur ws://localhost:{WS_PORT}")
        print("[INFO] En attente de connexions...")
        print("       (Assurez-vous qu'Assetto Corsa est lancé)\n")

        # Boucle principale : c'est ici que ça tourne pour de vrai
        await telemetry_server.broadcast_telemetry()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n[STOP] Arrêt du serveur...")
    except Exception as e:
        print(f"\n[ERR]  Erreur fatale: {e}")

