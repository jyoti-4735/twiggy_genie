import os
import socket
import tempfile
import threading
import time

# Must be set before the app is imported.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["ENFORCE_OPEN_HOURS"] = "false"
os.environ["GEMINI_API_KEY"] = ""  # tests never call a real model
os.environ["LLM_API_KEY"] = ""

import httpx  # noqa: E402
import pytest  # noqa: E402
import uvicorn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, create_app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    def make(diet="nonveg", allergens=(), city="Bengaluru", budget=500):
        res = client.post("/api/eval/token", json={
            "diet": diet, "allergens": list(allergens), "city": city, "budget": budget})
        assert res.status_code == 200, res.text
        return {"Authorization": f"Bearer {res.json()['token']}"}
    return make


@pytest.fixture(scope="session")
def url():
    """A real server on a free port, for MCP clients."""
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


def new_token(url, **profile):
    body = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500, **profile}
    return httpx.post(f"{url}/api/eval/token", json=body).json()["token"]
