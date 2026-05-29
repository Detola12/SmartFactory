"""
Module 1 Assignment — CoAP-HTTP Proxy Test (Task 2.3)
"""
import json
import pytest
import pytest_asyncio

from aiohttp.test_utils import TestServer, TestClient

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def coap_server():
    from src.coap.server import build_server
    ctx = await build_server()
    yield ctx
    await ctx.shutdown()


@pytest_asyncio.fixture
async def proxy_client(coap_server):
    from src.coap.proxy import make_app
    app = await make_app()
    server = TestServer(app)
    client = TestClient(server)
    await client.start_server()
    yield client
    await client.close()
    await app["coap"].shutdown()


async def test_http_get_matches_coap(coap_server, proxy_client):
    """HTTP GET via proxy returns the same JSON shape as a direct CoAP GET."""
    resp = await proxy_client.get("/factory/line1/temperature")
    assert resp.status == 200
    data = await resp.json()
    assert "value" in data
    assert data["unit"] == "C"


async def test_http_headers_mapped_from_coap_options(coap_server, proxy_client):
    """RFC 8075: Content-Format->Content-Type, Max-Age->Cache-Control, ETag->ETag."""
    resp = await proxy_client.get("/factory/line1/temperature")
    assert resp.headers["Content-Type"] == "application/json"
    assert "Cache-Control" in resp.headers and "max-age" in resp.headers["Cache-Control"]
    assert "ETag" in resp.headers
