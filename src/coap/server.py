"""
Module 1 Assignment — Task 2.1
CoAP Sensor Resource Server

Run with:  python -m src.coap.server
"""

import asyncio
import hashlib
import json
import logging
import random
import socket
from datetime import datetime, timezone

import aiocoap
import aiocoap.resource as resource
from aiocoap import Code, Message

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

# ── Sensor simulation helpers ─────────────────────────────────────────────────

SENSOR_CONFIG = {
    "temperature": {"unit": "C",    "base": 70.0, "noise": 3.0},
    "vibration":   {"unit": "mm/s", "base": 1.2,  "noise": 0.3},
    "power":       {"unit": "kW",   "base": 45.0, "noise": 5.0},
}

def _sim(sensor: str) -> dict:
    cfg = SENSOR_CONFIG[sensor]
    return {
        "value": round(cfg["base"] + random.gauss(0, cfg["noise"]), 3),
        "unit":  cfg["unit"],
        "ts":    datetime.now(timezone.utc).isoformat(),
    }

def _json(data: dict) -> bytes:
    return json.dumps(data).encode()


# ── Observable Sensor Resource ────────────────────────────────────────────────

class SensorResource(resource.ObservableResource):
    """
    An observable CoAP resource that represents a single sensor on a line.
    """

    def __init__(self, line: str, sensor_type: str):
        super().__init__()
        self.line        = line
        self.sensor_type = sensor_type
        self._reading    = _sim(sensor_type)
        self._task = None
        try:
            self._task = asyncio.get_running_loop().create_task(self._update_loop())
        except RuntimeError:
            self._task = None  # no running loop yet — start lazily on first render

    async def _update_loop(self) -> None:
        while True:
            await asyncio.sleep(5)
            self._reading = _sim(self.sensor_type)
            self.updated_state()

    async def render_get(self, request: Message) -> Message:
        if self._task is None:
            try:
                self._task = asyncio.get_running_loop().create_task(self._update_loop())
            except RuntimeError:
                pass
        payload = _json(self._reading)
        msg = Message(code=Code.CONTENT, payload=payload, content_format=50)
        msg.opt.max_age = 4
        msg.opt.etag = hashlib.sha256(payload).digest()[:8]
        return msg


# ── Actuator Resource ─────────────────────────────────────────────────────────

class ActuatorResource(resource.Resource):
    """
    A CoAP resource representing a controllable fan actuator.
    """

    def __init__(self):
        super().__init__()
        self._state = "OFF"

    async def render_get(self, request: Message) -> Message:
        return Message(code=Code.CONTENT, payload=_json({"state": self._state}),
                       content_format=50)

    async def render_put(self, request: Message) -> Message:
        try:
            data  = json.loads(request.payload)
            state = data["state"]
        except (json.JSONDecodeError, ValueError, KeyError, TypeError):
            return Message(code=Code.BAD_REQUEST, payload=b'{"error":"malformed"}',
                           content_format=50)
        if state not in ("ON", "OFF"):
            return Message(code=Code.BAD_REQUEST, payload=b'{"error":"invalid state"}',
                           content_format=50)
        self._state = state
        return Message(code=Code.CHANGED, payload=_json({"state": self._state}),
                       content_format=50)


# ── Block-wise Manifest Resource ──────────────────────────────────────────────

class ManifestResource(resource.Resource):
    """
    A large resource that triggers CoAP Block2 transfer.
    """

    async def render_get(self, request: Message) -> Message:
        entries = []
        for i in range(60):
            entries.append({
                "component":  f"sensor-fw-{i:03d}",
                "version":    f"2.{i}.0",
                "sha256":     ("%064x" % (i * 7919))[:64],
                "url":        f"https://updates.smartfactory.local/fw/sensor-{i:03d}.bin",
                "size_bytes": 4096 + i,
            })
        doc = {
            "manifest_version": 1,
            "generated":        datetime.now(timezone.utc).isoformat(),
            "entries":          entries,
        }
        payload = json.dumps(doc).encode()
        assert len(payload) >= 3072
        return Message(code=Code.CONTENT, payload=payload, content_format=50)


# ── Resource Tree & Server Setup ──────────────────────────────────────────────

async def build_server() -> aiocoap.Context:
    """
    Build the CoAP resource tree and create the server context.
    """
    root = resource.Site()
    root.add_resource(['factory', 'line1', 'temperature'], SensorResource('line1', 'temperature'))
    root.add_resource(['factory', 'line1', 'vibration'],   SensorResource('line1', 'vibration'))
    root.add_resource(['factory', 'line1', 'power'],       SensorResource('line1', 'power'))
    root.add_resource(['factory', 'line2', 'temperature'], SensorResource('line2', 'temperature'))
    root.add_resource(['actuator', 'line1', 'fan'],        ActuatorResource())
    root.add_resource(['factory', 'manifest'],             ManifestResource())
    root.add_resource(['.well-known', 'core'],
                      resource.WKCResource(root.get_resources_as_linkheader))

    # bind to whatever "localhost" resolves to (IPv4 or IPv6) on this host
    host = socket.getaddrinfo("localhost", 5683, type=socket.SOCK_DGRAM)[0][4][0]
    context = await aiocoap.Context.create_server_context(root, bind=(host, 5683))
    return context


async def main() -> None:
    context = await build_server()
    log.info("CoAP server running on coap://localhost:5683")
    log.info("Resources: /factory/line1/{temperature,vibration,power}, /factory/line2/temperature, "
             "/actuator/line1/fan, /factory/manifest")
    await asyncio.get_event_loop().create_future()  # run forever


if __name__ == "__main__":
    asyncio.run(main())
