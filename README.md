# AC_TELEMETRY

Un petit dashboard temps réel pour **Assetto Corsa**. Il affiche la vitesse,
le RPM et le rapport engagé dans une page web, pour pouvoir poser ça sur un
deuxième écran ou un téléphone à côté du volant.

![Dashboard](screen.png)

## Pourquoi j'ai fait ça

Je joue à AC avec un volant et je voulais un tableau de bord séparé, comme
les overlays de F1 mais fait maison. C'était aussi un bon prétexte pour
toucher à plein de trucs : lire de la mémoire partagée Windows, faire du
WebSocket en Python, et avoir un front réactif sans framework.

## Comment ça marche (en gros)

```
Assetto Corsa  →  sim_info.py  →  server.py  →  WebSocket  →  app.js
 (mémoire partagée)  (lit la mém)   (broadcast)                (affiche)
```

1. AC publie sa physique dans un bloc mémoire Windows.
2. `sim_info.py` ouvre ce bloc et décode 3 champs (vitesse, RPM, rapport).
3. `server.py` lit ça toutes les 50 ms et l'envoie en JSON à tous les clients WebSocket.
4. `app.js` reçoit et met à jour le DOM.

Le serveur expose **2 endpoints WebSocket** :
- un direct sur le port `8765` pour l'accès local rapide ;
- un sous `/ws` sur le port HTTP `8080`, parce que **Ngrok ne tunnelise que du HTTP**.

## Stack

- **Backend** : Python 3.8+, `asyncio`, `aiohttp`, `websockets`
- **Frontend** : HTML/CSS/JS vanilla, zéro dépendance
- **Mobile** : Ngrok pour exposer le dashboard sur le téléphone

## Installation

Il te faut Python 3.8+ et Assetto Corsa sur la même machine (Windows).

```bash
pip install -r requirements.txt
```

Si tu veux changer les ports par défaut, copie `.env.example` en `.env`
et modifie ce qu'il faut.

## Lancement

**En local :**

```bash
python server.py
```

Puis ouvre `http://localhost:8080`. (Ou double-clic sur `start_server.bat`.)

**Depuis un téléphone (via Ngrok) :**

```bash
python server.py
ngrok http 8080
```

Puis ouvre l'URL HTTPS de Ngrok sur ton tel. (Ou `start_with_ngrok.bat`.)

## Structure

```
server.py              # Le serveur WebSocket + HTTP
sim_info.py            # Lecture de la mémoire partagée AC
index.html / app.js    # Frontend
styles.css             # Le style cyber-brutalist
start_server.bat       # Lancement rapide
start_with_ngrok.bat   # Lancement + tunnel
requirements.txt       # Dépendances Python
.env.example           # Config (copier en .env si besoin)
```

## Dépannage rapide

| Problème | Solution |
|---|---|
| Page bloquée sur "WAITING AC..." | AC n'est pas lancé ou tu n'es pas encore sur le circuit |
| `Address already in use` | Un autre programme utilise le port 8080 ou 8765 |
| Page inaccessible depuis le téléphone | Vérifie le pare-feu Windows, ou utilise Ngrok |

## Licence

Projet perso — Edwyn Houillier.
