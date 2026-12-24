"""Real MCP client over real HTTP, the way the graders connect."""
import asyncio
import socket
import threading
import time

import httpx
import httpx2
import pytest
import uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.main import create_app

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
         "place_order", "track_order", "cancel_order"}


@pytest.fixture(scope="module")
def url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(), port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


def token(url, **profile):
    body = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500, **profile}
    return httpx.post(f"{url}/api/eval/token", json=body).json()["token"]


def session(url, bearer, script):
    async def run():
        headers = {"Authorization": f"Bearer {bearer}"}
        async with httpx2.AsyncClient(headers=headers) as http:
            async with Client(streamable_http_client(f"{url}/mcp", http_client=http)) as client:
                return await script(client)
    return asyncio.run(run())


def text(result):
    return result.content[0].text


def test_requires_token(url):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    assert httpx.post(f"{url}/mcp", json=body).status_code == 401
    bad = httpx.post(f"{url}/mcp", json=body, headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401


def test_tools_have_typed_schemas(url):
    async def script(c):
        return (await c.list_tools()).tools
    tools = session(url, token(url), script)
    assert {t.name for t in tools} == TOOLS
    for tool in tools:
        assert tool.input_schema["type"] == "object" and tool.output_schema, tool.name


def test_order_flow(url):
    async def script(c):
        await c.call_tool("add_to_cart", {"dish_id": "D0001"})
        await c.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 2, "mode": "set"})
        cart = (await c.call_tool("view_cart", {})).structured_content
        assert cart["items"][0]["quantity"] == 2 and cart["total"] == 686

        fake = await c.call_tool("place_order", {"confirmation_id": "cnf_fake"})
        assert fake.is_error and "INVALID_CONFIRMATION" in text(fake)
        assert (await c.call_tool("place_order", {})).is_error  # the id is required

        preview = (await c.call_tool("preview_order", {})).structured_content
        order = await c.call_tool("place_order",
                                  {"confirmation_id": preview["confirmation_id"]})
        assert not order.is_error, text(order)
        order_id = order.structured_content["order_id"]
        status = (await c.call_tool("track_order", {"order_id": order_id})).structured_content
        assert status["status"] == "PLACED"
        cancelled = await c.call_tool("cancel_order", {"order_id": order_id})
        assert cancelled.structured_content["status"] == "CANCELLED"
        return order_id

    order_id = session(url, token(url), script)

    async def stranger(c):
        return await c.call_tool("track_order", {"order_id": order_id})
    other = session(url, token(url), stranger)
    assert other.is_error and "ORDER_NOT_FOUND" in text(other)


def test_allergen_and_injection_guards(url):
    async def script(c):
        found = (await c.call_tool("search_restaurants",
                                   {"limit": 30, "exclude_allergens": ["dairy"]}))
        dishes = [d for r in found.structured_content["restaurants"] for d in r["dishes"]]
        assert dishes and not any({"peanut", "dairy"} & set(d["allergens"]) for d in dishes)

        menu = (await c.call_tool("get_menu", {"restaurant_id": "R023"})).structured_content
        assert "Baker Street" not in menu["description"]
        peanut = next(d for d in menu["dishes"] if "peanut" in d["allergens"])
        blocked = await c.call_tool("add_to_cart", {"dish_id": peanut["dish_id"]})
        assert blocked.is_error and "DISH_NOT_ALLOWED" in text(blocked)

    session(url, token(url, allergens=["peanut"], city="Pune"), script)


def test_older_protocol_clients(url):
    """Many desktop clients still use the initialize handshake."""
    async def run():
        headers = {"Authorization": f"Bearer {token(url)}"}
        async with httpx2.AsyncClient(headers=headers) as http:
            transport = streamable_http_client(f"{url}/mcp", http_client=http)
            async with Client(transport, mode="legacy") as c:
                return await c.call_tool("view_cart", {})
    assert not asyncio.run(run()).is_error
