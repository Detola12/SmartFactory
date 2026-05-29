"""
Module 1 Assignment — Task 2.2
CoAP Observer Client

Run with:  python -m src.coap.observer
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

import aiocoap
from aiocoap import Message, Code

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

SERVER_BASE = "coap://localhost"
OBSERVE_DURATION = 60   # seconds before clean deregister


class FactoryObserver:
    """Observes CoAP sensor resources and reassembles Block2 transfers."""

    def __init__(self):
        self._ctx = None
        self._last_seq: dict[str, int] = {}     # uri -> last observe sequence number
        self._stale_count: dict[str, int] = {}  # uri -> stale notification count

    # ── Setup ──────────────────────────────────────────────────────────────────

    async def start(self) -> None:
        """Create the aiocoap client context."""
        self._ctx = await aiocoap.Context.create_client_context()

    async def stop(self) -> None:
        """Clean up the context."""
        if self._ctx:
            await self._ctx.shutdown()

    # ── Observation ────────────────────────────────────────────────────────────

    async def observe_resource(self, uri: str) -> None:
        """Register an Observe on a single resource and handle each notification
        until OBSERVE_DURATION elapses, then cancel the observation and deregister."""
        request = Message(code=Code.GET, uri=uri)
        request.opt.observe = 0
        pr = self._ctx.request(request)

        async def _run():
            first = await pr.response
            self._handle_notification(uri, first)
            async for response in pr.observation:
                self._handle_notification(uri, response)

        try:
            await asyncio.wait_for(_run(), timeout=OBSERVE_DURATION)
        except asyncio.TimeoutError:
            pass
        finally:
            pr.observation.cancel()
            log.info(f"Deregistered from {uri}")

    @staticmethod
    def _is_newer(seq: int, last: int) -> bool:
        # RFC 7641 §3.4 ordering over a 2^24 sequence space
        return (last < seq < last + 2**23) or (seq < last - 2**23)

    def _handle_notification(self, uri: str, response: Message) -> None:
        """Process one Observe notification: drop and count stale notifications using
        RFC 7641 sequence ordering, otherwise record the sequence number, parse the
        JSON payload, and log the reading."""
        seq = response.opt.observe
        last = self._last_seq.get(uri)
        if seq is not None and last is not None and not self._is_newer(seq, last):
            self._stale_count[uri] = self._stale_count.get(uri, 0) + 1
            log.warning(f"STALE notification on {uri}: seq={seq} <= last={last}")
            return
        if seq is not None:
            self._last_seq[uri] = seq
        try:
            data = json.loads(response.payload)
            val, unit, ts = data.get("value"), data.get("unit", ""), data.get("ts", "")
        except (json.JSONDecodeError, ValueError):
            val, unit, ts = response.payload, "", ""
        log.info(f"[OBSERVE] {uri}  seq={seq}  val={val} {unit}  @ {ts}")

    # ── Block2 Transfer ────────────────────────────────────────────────────────

    async def fetch_manifest(self) -> None:
        """GET /factory/manifest, letting aiocoap reassemble the Block2 transfer,
        then log the payload size, the number of firmware entries, and the Block2
        block size when present."""
        request = Message(code=Code.GET, uri=f"{SERVER_BASE}/factory/manifest")
        response = await self._ctx.request(request).response
        payload = response.payload
        log.info(f"Manifest received: {len(payload)} bytes")
        data = json.loads(payload)
        entries = data.get("entries", data) if isinstance(data, dict) else data
        log.info(f"Firmware entries in manifest: {len(entries)}")
        if response.opt.block2 is not None:
            log.info(f"Block2: blocks of size {response.opt.block2.size}")
        log.info("Block2 transfer complete")

    # ── Run ────────────────────────────────────────────────────────────────────

    async def run(self) -> None:
        """Observe the line1 and line2 temperature resources concurrently, then fetch
        the manifest and print the per-URI stale notification summary."""
        await self.start()
        try:
            await asyncio.gather(
                self.observe_resource(f"{SERVER_BASE}/factory/line1/temperature"),
                self.observe_resource(f"{SERVER_BASE}/factory/line2/temperature"),
            )
            await self.fetch_manifest()
            log.info("── Stale notification summary ──")
            for uri, c in self._stale_count.items():
                log.info(f"  {uri}: {c} stale")
        finally:
            await self.stop()


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    observer = FactoryObserver()
    asyncio.run(observer.run())
