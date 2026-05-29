#!/usr/bin/env bash
# capture.sh — capture MQTT + CoAP traffic for Task 4
# Requires: tshark  (brew install --cask wireshark  /  apt install tshark)
set -e

DURATION=30
OUTDIR="captures"

# Detect loopback interface: lo0 on macOS, lo on Linux
if ifconfig lo0 >/dev/null 2>&1; then IFACE="lo0"; else IFACE="lo"; fi

mkdir -p "$OUTDIR"
echo "Capturing on $IFACE for ${DURATION}s. Run publisher + CoAP server in other terminals."

echo "[1/2] MQTT (port 1883)..."
tshark -i "$IFACE" -f "port 1883" -w "$OUTDIR/mqtt.pcap" -a duration:"$DURATION" &
PID_MQTT=$!

echo "[2/2] CoAP (udp port 5683)..."
tshark -i "$IFACE" -f "udp port 5683" -w "$OUTDIR/coap.pcap" -a duration:"$DURATION" &
PID_COAP=$!

wait $PID_MQTT $PID_COAP
echo "Saved:"; ls -lh "$OUTDIR"/*.pcap 2>/dev/null || echo "  (no pcap — is tshark installed?)"
echo "Quick check:"; tshark -r "$OUTDIR/mqtt.pcap" -Y mqtt 2>/dev/null | head -5 || true
