#!/usr/bin/env bash
# setup.sh — SmartFactory IoT (MQTT + CoAP) environment setup.
# Run once: bash setup.sh
set -e
echo "=================================================="
echo " SmartFactory IoT (MQTT + CoAP) — Environment Setup"
echo "=================================================="

# ── Python virtualenv (3.13) ──────────────────────────────────────────────
echo ""
echo "[1/4] Creating .venv on python@3.13..."
PY313="$(command -v python3.13 || echo /opt/homebrew/opt/python@3.13/bin/python3.13)"
if [ ! -x "$PY313" ]; then
    echo "      python3.13 not found. Install it (e.g. 'brew install python@3.13') and re-run."
    exit 1
fi
"$PY313" -m venv .venv
echo "      $(.venv/bin/python --version)"

# ── Python dependencies (pinned) ───────────────────────────────────────────────
echo ""
echo "[2/4] Installing Python dependencies..."
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install -r requirements.txt
echo "      Installed: paho-mqtt 1.6.1, aiocoap, aiohttp, pytest stack."

# ── Docker service (Mosquitto only) ─────────────────────────────────────────────
echo ""
echo "[3/4] Starting Mosquitto (MQTT broker, port 1883)..."
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    docker compose up -d mosquitto
    sleep 3
    docker compose ps
else
    echo "      Docker not found. Start Mosquitto manually: mosquitto -c config/mosquitto.conf"
fi

# ── Sanity check ────────────────────────────────────────────────────────────────
echo ""
echo "[4/4] Sanity checks..."
.venv/bin/python -c "import paho.mqtt.client, aiocoap, aiohttp; print('      imports ok')"

echo ""
echo "=================================================="
echo " Setup complete."
echo ""
echo " Next:"
echo "   .venv/bin/pytest tests/ -v            # 24 tests"
echo "   .venv/bin/python -m src.mqtt.publisher"
echo "   .venv/bin/python -m src.coap.server"
echo ""
echo " Packet capture (Task 4) needs tshark:"
echo "   brew install --cask wireshark   # macOS"
echo "   bash scripts/capture.sh"
echo "=================================================="
