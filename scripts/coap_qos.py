"""
scripts/coap_qos.py — measure CoAP NON vs CON delivery + latency.
Run the CoAP server first:  python -m src.coap.server
Then:  python scripts/coap_qos.py
Optionally enable loss first: sudo bash scripts/inject_loss.sh on
"""
import asyncio
import time

import aiocoap
from aiocoap import Code, Message
from aiocoap.numbers.types import Type

URI = "coap://localhost/factory/line1/temperature"
N   = 100


async def measure(ctx, msg_type, label):
    sent = received = 0
    latencies = []
    for _ in range(N):
        req = Message(code=Code.GET, uri=URI)
        req.mtype = msg_type
        sent += 1
        t0 = time.time()
        try:
            resp = await asyncio.wait_for(ctx.request(req).response, timeout=2.0)
            if resp.code == Code.CONTENT:
                received += 1
                latencies.append((time.time() - t0) * 1000)
        except (asyncio.TimeoutError, Exception):
            pass
        await asyncio.sleep(0.05)
    lost = sent - received
    avg  = sum(latencies) / len(latencies) if latencies else 0.0
    print(f"CoAP {label:<3}  sent={sent:>4}  recv={received:>4}  "
          f"lost={lost:>4} ({lost/sent*100:5.1f}%)  avg_lat={avg:6.1f} ms")


async def main():
    ctx = await aiocoap.Context.create_client_context()
    print("=" * 60)
    await measure(ctx, Type.NON, "NON")
    await measure(ctx, Type.CON, "CON")
    print("=" * 60)
    await ctx.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
