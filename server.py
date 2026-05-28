"""Serveur AC_TELEMETRY : lit AC et push en WebSocket (+ sert le frontend)."""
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

load_dotenv()

WS_PORT = int(os.getenv("WS_PORT", "8765"))
HTTP_PORT = int(os.getenv("HTTP_PORT", "8080"))
UPDATE_INTERVAL = float(os.getenv("UPDATE_INTERVAL", "0.05"))


class TelemetryServer:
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
        # Boucle principale : lit AC et envoie à tout le monde
        while True:
            try:
                data = self.sim_info.get_telemetry_data()

                if not data["connected"]:
                    self.sim_info.reconnect()
                    data = self.sim_info.get_telemetry_data()

                message = json.dumps(data)

                if self.clients:
                    disconnected = set()
                    for client in self.clients:
                        try:
                            # aiohttp et websockets ont pas la même API
                            if hasattr(client, 'send_str'):
                                await client.send_str(message)
                            else:
                                await client.send(message)
                        except (websockets.exceptions.ConnectionClosed, ConnectionResetError, OSError):
                            disconnected.add(client)

                    self.clients -= disconnected
                    if disconnected:
                        print(f"[INFO] {len(disconnected)} client(s) nettoyé(s)")

                await asyncio.sleep(UPDATE_INTERVAL)

            except Exception as e:
                print(f"[ERR]  Erreur lors de la diffusion: {e}")
                await asyncio.sleep(1)

    async def websocket_handler(self, websocket):
        # WS direct port 8765
        await self.register_client(websocket)
        try:
            await websocket.wait_closed()
        finally:
            await self.unregister_client(websocket)

    async def websocket_http_handler(self, request):
        # WS via HTTP, celui qui passe par Ngrok
        ws = WebSocketResponse()
        await ws.prepare(request)

        await self.register_client(ws)
        try:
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
        # Évite d'avoir 3 fonctions identiques pour html/css/js
        file_path = Path(__file__).parent / filename

        async def handler(request):
            if not file_path.exists():
                return Response(text=f"{filename} not found", status=404)
            content = file_path.read_text(encoding='utf-8')
            return Response(text=content, content_type=content_type)

        return handler


async def start_http_server(telemetry_server):
    app = web.Application()

    app.router.add_get('/', telemetry_server._serve_static_file('index.html', 'text/html'))
    app.router.add_get('/styles.css', telemetry_server._serve_static_file('styles.css', 'text/css'))
    app.router.add_get('/app.js', telemetry_server._serve_static_file('app.js', 'application/javascript'))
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
        if "address already in use" in str(e).lower():
            print(f"[ERR]  Le port {HTTP_PORT} est déjà utilisé.")
            print(f"       Fermez le programme qui l'utilise, ou changez HTTP_PORT dans .env.")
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

    await start_http_server(telemetry_server)

    async with websockets.serve(telemetry_server.websocket_handler, "0.0.0.0", WS_PORT):
        print(f"[OK]   Serveur WebSocket dédié démarré sur ws://localhost:{WS_PORT}")
        print("[INFO] En attente de connexions...")
        print("       (Assurez-vous qu'Assetto Corsa est lancé)\n")

        await telemetry_server.broadcast_telemetry()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n[STOP] Arrêt du serveur...")
    except Exception as e:
        print(f"\n[ERR]  Erreur fatale: {e}")

