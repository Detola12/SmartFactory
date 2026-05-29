#!/usr/bin/env bash
# inject_loss.sh on|off — add/remove ~10% packet loss on loopback.
# Linux: tc netem.  macOS: dnctl + pfctl dummynet.  Requires sudo.
set -e
ACTION="${1:-on}"

if command -v tc >/dev/null 2>&1; then
  # Linux
  if [ "$ACTION" = "on" ]; then
    sudo tc qdisc add dev lo root netem loss 10% || sudo tc qdisc change dev lo root netem loss 10%
    echo "Linux: 10% loss on lo"
  else
    sudo tc qdisc del dev lo root 2>/dev/null || true
    echo "Linux: loss removed"
  fi
elif command -v dnctl >/dev/null 2>&1; then
  # macOS (dummynet via pf)
  if [ "$ACTION" = "on" ]; then
    sudo dnctl pipe 1 config plr 0.1
    echo 'dummynet in proto tcp from any to any port 1883 pipe 1
dummynet in proto udp from any to any port 5683 pipe 1' | sudo pfctl -f - -e
    echo "macOS: 10% loss on ports 1883/5683"
  else
    sudo pfctl -d 2>/dev/null || true
    sudo dnctl -q flush 2>/dev/null || true
    echo "macOS: loss removed"
  fi
else
  echo "No tc or dnctl found — cannot inject loss on this host."; exit 1
fi
