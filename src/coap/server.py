"""
Module 1 Assignment — Task 2.1
CoAP Sensor Resource Server

Complete all TODO sections. The resource classes must match the
URIs and behaviours listed in the assignment spec.

Run with:  python -m src.coap.server
"""

import asyncio
import json
import logging
import os
import random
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
        try:
            loop = asyncio.get_running_loop()
            self._update_task = loop.create_task(self._update_loop())
        except RuntimeError:
            self._update_task = None

    async def _update_loop(self) -> None:
        while True:
            await asyncio.sleep(5)
            self._reading = _sim(self.sensor_type)
            self.updated_state()

    async def render_get(self, request: Message) -> Message:
        return Message(
            code=Code.CONTENT,
            payload=_json(self._reading),
            content_format=50,
        )


# ── Actuator Resource ─────────────────────────────────────────────────────────

class ActuatorResource(resource.Resource):
    """A CoAP resource representing a controllable fan actuator."""

    def __init__(self):
        super().__init__()
        self._state = "OFF"

    async def render_get(self, request: Message) -> Message:
        return Message(
            code=Code.CONTENT,
            payload=_json({"state": self._state}),
            content_format=50,
        )

    async def render_put(self, request: Message) -> Message:
        try:
            data = json.loads(request.payload.decode())
            state = data.get("state")
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
            return Message(code=Code.BAD_REQUEST)

        if state not in ("ON", "OFF"):
            return Message(code=Code.BAD_REQUEST)

        self._state = state
        return Message(code=Code.CHANGED)


# ── Block-wise Manifest Resource ──────────────────────────────────────────────

class ManifestResource(resource.Resource):
    """A large resource that triggers CoAP Block2 transfer."""

    def __init__(self):
        super().__init__()
        entries = []
        for i in range(50):
            entries.append({
                "sensor_id": f"sensor-{i:03d}",
                "firmware_version": f"2.{i % 10}.{i % 5}",
                "checksum": f"sha256:{os.urandom(16).hex()}",
                "update_url": f"https://updates.smartfactory.example/fw/sensor-{i:03d}.bin",
                "release_notes": "Performance and stability improvements for telemetry firmware.",
            })
        manifest = {
            "version": "2024.1",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "entries": entries,
        }
        payload = json.dumps(manifest).encode()
        while len(payload) < 3072:
            manifest["padding"] = manifest.get("padding", "") + "x" * 64
            payload = json.dumps(manifest).encode()
        self._payload = payload

    async def render_get(self, request: Message) -> Message:
        return Message(
            code=Code.CONTENT,
            payload=self._payload,
            content_format=50,
        )


# ── Resource Tree & Server Setup ──────────────────────────────────────────────

async def build_server() -> aiocoap.Context:
    root = resource.Site()

    root.add_resource(
        ["factory", "line1", "temperature"],
        SensorResource("line1", "temperature"),
    )
    root.add_resource(
        ["factory", "line1", "vibration"],
        SensorResource("line1", "vibration"),
    )
    root.add_resource(
        ["factory", "line1", "power"],
        SensorResource("line1", "power"),
    )
    root.add_resource(
        ["factory", "line2", "temperature"],
        SensorResource("line2", "temperature"),
    )
    root.add_resource(["actuator", "line1", "fan"], ActuatorResource())
    root.add_resource(["factory", "manifest"], ManifestResource())

    root.add_resource(
        [".well-known", "core"],
        resource.WKCResource(root.get_resources_as_linkheader),
    )

    context = await aiocoap.Context.create_server_context(
        root, bind=("127.0.0.1", 5683)
    )
    return context


async def main() -> None:
    context = await build_server()
    log.info("CoAP server running on coap://localhost:5683")
    log.info("Resources: /factory/line{1,2}/{temperature,vibration,power}, /actuator/line1/fan, /factory/manifest")
    await asyncio.get_event_loop().create_future()  # run forever


if __name__ == "__main__":
    asyncio.run(main())
