"""
Module 1 Assignment — Task 2.2
CoAP Observer Client

Complete all TODO sections.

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
OBS_MAX = 1 << 24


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
        request = Message(code=Code.GET, uri=uri, observe=0)
        protocol_request = self._ctx.request(request)

        async def _observe_loop():
            try:
                async for response in protocol_request.observation:
                    self._handle_notification(uri, response)
            except asyncio.CancelledError:
                raise

        task = asyncio.create_task(_observe_loop())
        try:
            await asyncio.sleep(OBSERVE_DURATION)
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            cancel_req = Message(code=Code.GET, uri=uri, observe=1)
            await self._ctx.request(cancel_req).response
            log.info(f"Deregistered from {uri}")

    def _is_stale(self, seq: int, last: int) -> bool:
        if seq > last:
            return False
        if seq < last and (last - seq) > (OBS_MAX // 2):
            return False
        return True

    def _handle_notification(self, uri: str, response: Message) -> None:
        seq = response.opt.observe
        if seq is None:
            return

        last = self._last_seq.get(uri)
        if last is not None and self._is_stale(seq, last):
            self._stale_count[uri] = self._stale_count.get(uri, 0) + 1
            log.warning(f"STALE notification on {uri}: seq={seq} <= last={last}")
            return

        self._last_seq[uri] = seq
        data = json.loads(response.payload.decode())
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3]
        log.info(
            f"[OBSERVE] {uri}  seq={seq}  val={data['value']} {data['unit']}  @ {ts}"
        )

    # ── Block2 Transfer ────────────────────────────────────────────────────────

    async def fetch_manifest(self) -> None:
        request = Message(code=Code.GET, uri=f"{SERVER_BASE}/factory/manifest")
        response = await self._ctx.request(request).response
        payload = response.payload
        log.info(f"Manifest received: {len(payload)} bytes")

        data = json.loads(payload.decode())
        if isinstance(data, dict) and "entries" in data:
            count = len(data["entries"])
        elif isinstance(data, list):
            count = len(data)
        else:
            count = len(data)
        log.info(f"Firmware entries in manifest: {count}")

        if response.opt.block2 is not None:
            log.info(f"Block2 option present: {response.opt.block2}")
        log.info("Block2 transfer complete")

    # ── Run ────────────────────────────────────────────────────────────────────

    async def run(self) -> None:
        await self.start()
        try:
            uris = [
                f"{SERVER_BASE}/factory/line1/temperature",
                f"{SERVER_BASE}/factory/line2/temperature",
            ]
            await asyncio.gather(*(self.observe_resource(uri) for uri in uris))
            await self.fetch_manifest()
            log.info("── Observe Summary ──────────────────────")
            for uri in uris:
                stale = self._stale_count.get(uri, 0)
                log.info(f"{uri}: {stale} stale notification(s)")
            log.info("─────────────────────────────────────────")
        finally:
            await self.stop()


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    observer = FactoryObserver()
    asyncio.run(observer.run())
