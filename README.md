# SmartFactory IoT — MQTT + CoAP Protocol Integration

**Real-Time Data Analytics for IoT** · Graduate Course · Module 1 Assignment
**Scope:** MQTT (Task 1) · CoAP (Task 2) · Packet Capture (Task 4) · Report (Task 5)

**Student:** Adegboye Emmanuel · 101038549

---

## Quick Start

```bash
# 1. Create a virtual environment — Python 3.13
python3.13 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
.venv/bin/pip install -r requirements.txt

# 3. Start the MQTT broker
docker compose up -d mosquitto

# 4. Run all tests (should report 24 passed)
.venv/bin/pytest tests/ -v
```

---

## Running Components

Open a separate terminal for each process. Always use `.venv/bin/python` — do not rely on a bare `python` from PATH.

```bash
# Task 1 — MQTT
.venv/bin/python -m src.mqtt.publisher       # Terminal 1 — 6-sensor publisher, per-sensor QoS, LWT
.venv/bin/python -m src.mqtt.subscriber      # Terminal 2 — wildcard subscriber, temp alerts, 30s summaries

# Task 2 — CoAP
.venv/bin/python -m src.coap.server          # Terminal 1 — observable resources, fan actuator, Block2 manifest
.venv/bin/python -m src.coap.observer        # Terminal 2 — observes temperature resources, stale detection
.venv/bin/python -m src.coap.proxy           # Terminal 3 — HTTP↔CoAP bridge on :8080 (RFC 8075 headers)
```

---

## Packet Capture (Task 4)

### Install tshark (macOS)

```bash
brew install --cask wireshark   # installs tshark alongside Wireshark GUI
```

### Capture MQTT + CoAP traffic

```bash
# With publisher/server running in other terminals:
bash scripts/capture.sh         # auto-detects lo0 (macOS) or lo (Linux)
# Output pcap files land in captures/
```

### Optional — packet loss injection + CoAP QoS measurement

```bash
# Inject 10% packet loss (needs sudo; macOS uses dnctl+pfctl, Linux uses tc)
sudo bash scripts/inject_loss.sh on

# Measure CoAP NON vs CON delivery rate and latency
.venv/bin/python scripts/coap_qos.py

# Remove loss injection
sudo bash scripts/inject_loss.sh off
```

---

## Repository Structure

```
starter_kit/
├── src/
│   ├── mqtt/
│   │   ├── publisher.py        # Task 1 — multi-sensor publisher (6 sensors, QoS, LWT, retained status)
│   │   └── subscriber.py       # Task 1 — wildcard subscriber, critical-temp alerts, 30s summaries
│   └── coap/
│       ├── server.py           # Task 2 — observable resources, fan actuator, Block2 manifest, /.well-known/core
│       ├── observer.py         # Task 2 — observes temperature resources, stale detection, Block2 reassembly
│       └── proxy.py            # Task 2 — custom aiohttp HTTP→CoAP bridge on :8080
├── tests/
│   ├── mqtt/
│   │   ├── test_publisher.py
│   │   └── test_qos_loss.py
│   └── coap/
│       ├── test_server.py
│       └── test_proxy.py
├── scripts/
│   ├── capture.sh              # Task 4 — tshark capture (MQTT + CoAP)
│   ├── inject_loss.sh          # Task 4 — 10% loss injection (on|off)
│   └── coap_qos.py             # Task 4 — NON vs CON delivery/latency measurement
├── report/
│   ├── packet_analysis.md      # Task 4 — packet annotation tables
│   └── comparison_report.md    # Task 5 — protocol comparison report
├── captures/                   # Task 4 — mqtt.pcap, coap.pcap
├── config/
│   └── mosquitto.conf
├── docker-compose.yml          # MQTT broker (Mosquitto)
├── requirements.txt
└── pytest.ini
```

---

## Infrastructure

| Service | Port | Notes |
|---------|------|-------|
| Mosquitto MQTT | 1883 | `docker compose up -d mosquitto` |
| CoAP server | 5683 (UDP) | started manually via `src.coap.server` |
| HTTP↔CoAP proxy | 8080 | started manually via `src.coap.proxy` |

```bash
docker compose up -d mosquitto    # start broker
docker compose down               # stop
docker compose logs -f mosquitto  # view logs
```

---

*Graduate Course: Real-Time Data Analytics for IoT · Module 1 Assignment*
