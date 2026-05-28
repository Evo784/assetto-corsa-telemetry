/** Frontend AC_TELEMETRY : WS + maj du DOM. */

class ACTelemetry {
    constructor() {
        this.ws = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 2000;
        this.lastPingTime = Date.now();
        this.updateInterval = null;

        // Local : WS direct ; sinon (Ngrok) : /ws sur la page
        const hostname = window.location.hostname;
        const isLocal = hostname === 'localhost' || hostname === '127.0.0.1';

        if (isLocal) {
            this.wsUrl = `ws://localhost:8765`;
        } else {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            this.wsUrl = `${protocol}//${window.location.host}/ws`;
        }

        console.log(`[WS] URL: ${this.wsUrl}`);

        this.init();
    }

    init() {
        // On chope tout d'un coup, plus simple après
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

        this.maxSpeed = 500;
        this.maxRpm = 10000;

        this.connect();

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
            this.lastPingTime = Date.now();
            this.updateTelemetry(data);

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
        // Backoff : 2s, 4s, 6s... max 10 essais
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
        if (this.elements.statusDot) {
            this.elements.statusDot.className = 'status-dot ' + (connected ? 'connected' : 'disconnected');
        }

        if (this.elements.statusText) {
            const labels = {
                'CONNECTING': 'CONNECTING...',
                'WAITING': 'WAITING AC...',
                'FAILED': 'CONNECTION FAILED'
            };
            this.elements.statusText.textContent = labels[status] || status;
        }
    }

    updateSystemStatus(status) {
        if (this.elements.systemStatus) {
            this.elements.systemStatus.textContent = status;
        }
    }

    updateTelemetry(data) {
        if (data.speed !== undefined) {
            const speed = Math.round(data.speed);
            this.updateValue(this.elements.speedValue, speed, 3);
            this.updateBar(this.elements.speedBar, speed, this.maxSpeed);
        }

        if (data.rpm !== undefined) {
            const rpm = Math.round(data.rpm);
            this.updateValue(this.elements.rpmValue, rpm, 4);
            this.updateBar(this.elements.rpmBar, rpm, this.maxRpm);
        }

        if (data.gear !== undefined) {
            this.updateGear(data.gear);
        }
    }

    // Maj du texte + flash CSS si ça a changé
    setText(element, text) {
        if (!element || element.textContent === text) return;
        element.classList.add('update');
        element.textContent = text;
        setTimeout(() => element.classList.remove('update'), 150);
    }

    updateValue(element, value, digits) {
        // padStart pour avoir "050" au lieu de "50"
        this.setText(element, value.toString().padStart(digits, '0'));
    }

    updateBar(element, value, max) {
        if (!element) return;
        const percentage = Math.min((value / max) * 100, 100);
        element.style.width = percentage + '%';
    }

    updateGear(gear) {
        // -1 = R, 0 = N, 1+ = vitesses
        let label = 'N';
        if (gear === -1) label = 'R';
        else if (gear > 0) label = gear.toString();
        this.setText(this.elements.gearValue, label);
    }

    updateLatency() {
        if (!this.elements.latency) return;

        // Pas un vrai ping, juste le délai depuis le dernier message
        const latency = Date.now() - this.lastPingTime;

        if (latency > 5000) {
            this.elements.latency.textContent = 'TIMEOUT';
            this.elements.latency.style.color = '#ff0000';
        } else {
            this.elements.latency.textContent = `${latency} ms`;
            this.elements.latency.style.color = latency < 100 ? '#ccff00' : '#ffaa00';
        }
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => new ACTelemetry());
} else {
    new ACTelemetry();
}
