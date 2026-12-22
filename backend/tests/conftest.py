import os
import tempfile

# Must be set before the app is imported.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["ENFORCE_OPEN_HOURS"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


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
