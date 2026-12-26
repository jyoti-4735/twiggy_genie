import json

import pytest

from app.core.config import settings

DISHES = json.loads((settings.data_dir / "dishes.json").read_text())
RESTAURANTS = {r["id"]: r for r in
               json.loads((settings.data_dir / "restaurants.json").read_text())}


def pick(city="Bengaluru", is_open=True, **match):
    for d in DISHES:
        r = RESTAURANTS[d["restaurant_id"]]
        if r["city"] == city and r["is_open"] == is_open and all(
                (v in d[k]) if k == "allergens" else d[k] == v for k, v in match.items()):
            return d
    raise LookupError(match)


def add(client, auth, dish_id, quantity=1, **extra):
    return client.post("/api/cart/items", headers=auth,
                       json={"dish_id": dish_id, "quantity": quantity, **extra})


def preview(client, auth):
    return client.post("/api/orders/preview", headers=auth, json={})


def place(client, auth, confirmation_id, **extra):
    return client.post("/api/orders", headers=auth,
                       json={"confirmation_id": confirmation_id, **extra})


def code(res):
    return res.json()["error"]["code"]


def test_signup_login_and_isolation(client):
    body = {"email": "a@example.com", "password": "secret-pass", "city": "pune",
            "diet": "veg", "allergens": ["peanuts"]}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    assert client.post("/api/auth/signup", json=body).status_code == 409
    token = client.post("/api/auth/login", json=body).json()["token"]
    profile = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"}).json()
    assert profile["city"] == "Pune" and profile["allergens"] == ["peanut"]
    assert client.get("/api/cart").status_code == 401


def test_search_never_returns_unsafe_dishes(client, make_user):
    auth = make_user("veg", ["dairy"])
    res = client.get("/api/restaurants", headers=auth,
                     params={"max_price": 300, "max_eta_minutes": 45, "limit": 30}).json()
    assert res
    for r in res:
        assert RESTAURANTS[r["restaurant_id"]]["is_open"]
        for d in r["dishes"]:
            assert d["veg_type"] == "veg" and "dairy" not in d["allergens"]
            assert d["price"] <= 300 and d["eta_minutes"] <= 45


@pytest.mark.parametrize("diet,allergens,match", [
    ("veg", [], {"veg_type": "nonveg"}),
    ("nonveg", ["peanut"], {"allergens": "peanut"}),
])
def test_cart_blocks_unsafe(client, make_user, diet, allergens, match):
    res = add(client, make_user(diet, allergens), pick(**match)["id"])
    assert code(res) == "DISH_NOT_ALLOWED"


def test_closed_and_other_city(client, make_user):
    auth = make_user()
    assert code(add(client, auth, pick(is_open=False)["id"])) == "DISH_NOT_ALLOWED"
    assert code(add(client, auth, pick(city="Mumbai")["id"])) == "DISH_NOT_ALLOWED"


def test_order_flow_and_confirmation_rules(client, make_user):
    auth, other = make_user(), make_user()
    assert add(client, auth, "D0001").status_code == 200
    assert code(place(client, auth, "cnf_made_up")) == "INVALID_CONFIRMATION"
    stale = preview(client, auth).json()["confirmation_id"]
    add(client, auth, "D0001")  # cart now differs from what the user saw
    assert code(place(client, auth, stale)) == "CART_CHANGED"
    conf = preview(client, auth).json()["confirmation_id"]
    assert code(place(client, other, conf)) == "INVALID_CONFIRMATION"
    order = place(client, auth, conf)
    assert order.status_code == 201 and order.json()["status"] == "PLACED"
    assert code(place(client, auth, conf)) == "CONFIRMATION_USED"
    url = f"/api/orders/{order.json()['order_id']}"
    assert client.get(url, headers=other).status_code == 404
    assert client.post(url + "/cancel", headers=auth).json()["status"] == "CANCELLED"


def test_expired_confirmation(client, make_user, monkeypatch):
    auth = make_user()
    add(client, auth, "D0001")
    monkeypatch.setattr(settings, "confirmation_ttl_seconds", -1)
    conf = preview(client, auth).json()["confirmation_id"]
    assert code(place(client, auth, conf)) == "CONFIRMATION_EXPIRED"


def test_high_value_needs_second_yes(client, make_user):
    auth = make_user()
    add(client, auth, "D0001", 10)  # 10 x ₹343
    p = preview(client, auth).json()
    assert p["needs_high_value_confirmation"]
    assert code(place(client, auth, p["confirmation_id"])) == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    assert place(client, auth, p["confirmation_id"],
                 confirm_high_value=True).status_code == 201


def test_status_advances(client, make_user, monkeypatch):
    auth = make_user()
    add(client, auth, "D0001")
    order = place(client, auth, preview(client, auth).json()["confirmation_id"]).json()
    monkeypatch.setattr(settings, "sim_seconds_per_minute", 1e-9)
    res = client.get(f"/api/orders/{order['order_id']}", headers=auth).json()
    assert res["status"] == "DELIVERED" and not res["can_cancel"]


def test_order_events_stream(client, make_user, monkeypatch):
    auth, other = make_user(), make_user()
    add(client, auth, "D0001")
    order = place(client, auth, preview(client, auth).json()["confirmation_id"]).json()
    monkeypatch.setattr(settings, "sim_seconds_per_minute", 1e-9)
    url = f"/api/orders/{order['order_id']}/events"
    assert client.get(url, headers=other).status_code == 404
    assert '"status": "DELIVERED"' in client.get(url, headers=auth).text
