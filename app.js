/**
 * Frontend AC_TELEMETRY.
 * Se connecte au WS du serveur, reçoit du JSON, met à jour le DOM.
 */

class ACTelemetry {
    constructor() {
        this.ws = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 2000;
        this.lastPingTime = Date.now();
        this.updateInterval = null;

        // En local on tape le WS direct (8765), sinon (Ngrok) on passe par /ws en HTTP(S)
        const hostname = window.location.hostname;
        const isLocal = hostname === 'localhost' || hostname === '127.0.0.1';

        if (isLocal) {
            this.wsUrl = `ws://localhost:8765`;
        } else {
            // wss:// si la page est en https, sinon ws://
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            this.wsUrl = `${protocol}//${window.location.host}/ws`;
        }

        console.log(`[WS] URL: ${this.wsUrl}`);

        this.init();
    }

    init() {
        // On chope tous les éléments une fois pour pas refaire getElementById en boucle
        this.elements = {
            statusDot: document.getElementById('statusDot'),
            statusText: document.getElementById('statusText'),
            speedValue: document.getElementById('speedValue'),
            speedBar: document.getElementById('speedBar'),
            rpmValue: document.getElementById('rpmValue'),
            rpmBar: document.getElementById('rpmBar'),
            gearValue: document.getElementById('gearValue'),
            systemStatus: document.getElementById('systemStatus'),
            latency: document.getElementById('latency')
        };

        // Valeurs max pour les barres (% = valeur / max)
        this.maxSpeed = 500;
        this.maxRpm = 10000;

        this.connect();

        // Petit refresh de la latence affichée toutes les secondes
        this.updateInterval = setInterval(() => this.updateLatency(), 1000);
    }

    connect() {
        try {
            console.log(`[WS] Connexion à ${this.wsUrl}...`);
            this.ws = new WebSocket(this.wsUrl);

            this.ws.onopen = () => this.onOpen();
            this.ws.onmessage = (event) => this.onMessage(event);
            this.ws.onerror = (error) => this.onError(error);
            this.ws.onclose = () => this.onClose();

        } catch (error) {
            console.error('[WS] Erreur de connexion:', error);
            this.updateStatus('ERROR', false);
            this.scheduleReconnect();
        }
    }

    onOpen() {
        console.log('[WS] Connecté');
        this.reconnectAttempts = 0;
        this.lastPingTime = Date.now();
        this.updateStatus('CONNECTED', true);
        this.updateSystemStatus('READY');
    }

    onMessage(event) {
        try {
            const data = JSON.parse(event.data);
            this.lastPingTime = Date.now();  // sert pour la latence
            this.updateTelemetry(data);

            // Le serveur dit si AC est OK ou pas
            if (data.connected !== undefined) {
                this.updateStatus(data.connected ? 'CONNECTED' : 'WAITING', data.connected);
            }

        } catch (error) {
            console.error('[WS] Erreur de parsing:', error);
        }
    }

    onError(error) {
        console.error('[WS] Erreur WebSocket:', error);
        this.updateStatus('ERROR', false);
    }

    onClose() {
        console.log('[WS] Fermé');
        this.updateStatus('DISCONNECTED', false);
        this.scheduleReconnect();
    }

    scheduleReconnect() {
        // Backoff linéaire : 2s, 4s, 6s... jusqu'à 10 essais
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            const delay = this.reconnectDelay * this.reconnectAttempts;
            console.log(`[WS] Reconnexion dans ${delay / 1000}s... (tentative ${this.reconnectAttempts}/${this.maxReconnectAttempts})`);

            setTimeout(() => this.connect(), delay);
        } else {
            console.error('[WS] Nombre maximum de tentatives de reconnexion atteint');
            this.updateStatus('FAILED', false);
            this.updateSystemStatus('OFFLINE');
        }
    }

    updateStatus(status, connected) {
        // La pastille verte / rouge
        if (this.elements.statusDot) {
            this.elements.statusDot.className = 'status-dot ' + (connected ? 'connected' : 'disconnected');
        }

        if (this.elements.statusText) {
            const statusTexts = {
                'CONNECTED': 'CONNECTED',
                'CONNECTING': 'CONNECTING...',
                'DISCONNECTED': 'DISCONNECTED',
                'ERROR': 'ERROR',
                'WAITING': 'WAITING AC...',
                'FAILED': 'CONNECTION FAILED'
            };
            this.elements.statusText.textContent = statusTexts[status] || status;
        }
    }

    updateSystemStatus(status) {
        if (this.elements.systemStatus) {
            this.elements.systemStatus.textContent = status;
        }
    }

    updateTelemetry(data) {
        // Vitesse
        if (data.speed !== undefined) {
            const speed = Math.round(data.speed);
            this.updateValue(this.elements.speedValue, speed, 3);
            this.updateBar(this.elements.speedBar, speed, this.maxSpeed);
        }

        // RPM
        if (data.rpm !== undefined) {
            const rpm = Math.round(data.rpm);
            this.updateValue(this.elements.rpmValue, rpm, 4);
            this.updateBar(this.elements.rpmBar, rpm, this.maxRpm);
        }

        // Rapport (N / R / 1-6)
        if (data.gear !== undefined) {
            this.updateGear(data.gear);
        }
    }

    updateValue(element, value, digits) {
        if (!element) return;

        // padStart pour avoir "050" au lieu de "50"
        const formatted = value.toString().padStart(digits, '0');

        // On update seulement si ça a changé (évite des reflows inutiles)
        if (element.textContent !== formatted) {
            element.classList.add('update');
            element.textContent = formatted;

            // Petite anim de flash (la classe .update est gérée en CSS)
            setTimeout(() => element.classList.remove('update'), 150);
        }
    }

    updateBar(element, value, max) {
        if (!element) return;

        // Cap à 100% si on dépasse le max
        const percentage = Math.min((value / max) * 100, 100);
        element.style.width = percentage + '%';
    }

    updateGear(gear) {
        if (!this.elements.gearValue) return;

        // AC : -1 = R, 0 = N, 1+ = vitesses
        let gearDisplay = 'N';
        if (gear === -1) gearDisplay = 'R';
        else if (gear > 0) gearDisplay = gear.toString();

        if (this.elements.gearValue.textContent !== gearDisplay) {
            this.elements.gearValue.classList.add('update');
            this.elements.gearValue.textContent = gearDisplay;

            setTimeout(() => this.elements.gearValue.classList.remove('update'), 150);
        }
    }

    updateLatency() {
        if (!this.elements.latency) return;

        // C'est pas un vrai ping : juste le temps depuis le dernier message reçu
        const latency = Date.now() - this.lastPingTime;

        if (latency > 5000) {
            this.elements.latency.textContent = 'TIMEOUT';
            this.elements.latency.style.color = '#ff0000';
        } else {
            this.elements.latency.textContent = `${latency} ms`;
            // Vert si rapide, orange sinon
            this.elements.latency.style.color = latency < 100 ? '#ccff00' : '#ffaa00';
        }
    }
}

// On démarre dès que le DOM est prêt
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => new ACTelemetry());
} else {
    new ACTelemetry();
}
