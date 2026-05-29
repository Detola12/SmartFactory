"""
Module 1 Assignment — Task 2.3
HTTP -> CoAP reverse proxy (custom bridge).

aiocoap has no HTTP gateway, so this small aiohttp server forwards HTTP GETs
to the CoAP server and maps CoAP options to HTTP headers per RFC 8075.

Run with:  python -m src.coap.proxy   (needs the CoAP server running)
"""
import asyncio
import logging

import aiocoap
from aiocoap import Code, Message
from aiohttp import web

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)

COAP_BASE = "coap://localhost"

# RFC 8075: CoAP Content-Format -> HTTP Content-Type
CF_TO_CONTENT_TYPE = {0: "text/plain", 50: "application/json", 60: "application/cbor"}


async def handle(request: web.Request) -> web.Response:
    path = request.match_info["path"]
    ctx  = request.app["coap"]
    coap_req  = Message(code=Code.GET, uri=f"{COAP_BASE}/{path}")
    coap_resp = await ctx.request(coap_req).response

    headers = {}
    cf = coap_resp.opt.content_format
    if cf is not None:
        headers["Content-Type"] = CF_TO_CONTENT_TYPE.get(int(cf), "application/octet-stream")
    if coap_resp.opt.max_age is not None:
        headers["Cache-Control"] = f"max-age={coap_resp.opt.max_age}"
    if coap_resp.opt.etag is not None:
        headers["ETag"] = '"' + coap_resp.opt.etag.hex() + '"'

    status = 200 if coap_resp.code == Code.CONTENT else 502
    return web.Response(body=coap_resp.payload, status=status, headers=headers)


async def make_app() -> web.Application:
    ctx = await aiocoap.Context.create_client_context()
    app = web.Application()
    app["coap"] = ctx
    app.router.add_get("/{path:.*}", handle)
    return app


async def main() -> None:
    app = await make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "localhost", 8080)
    await site.start()
    log.info("HTTP-CoAP proxy on http://localhost:8080")
    await asyncio.get_event_loop().create_future()  # run forever


if __name__ == "__main__":
    asyncio.run(main())
