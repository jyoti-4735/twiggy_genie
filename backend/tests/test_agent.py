"""The guardrails must hold even if the model misbehaves, so the model here is scripted."""
import asyncio
import json

import httpx
import pytest

from app.agent import guards
from app.agent.genie import Genie, new_state
from app.core.db import SessionLocal
from app.services.auth import user_for_token
from tests.conftest import new_token


class ScriptedLLM:
    def __init__(self):
        self.script, self.offered = [], []

    async def complete(self, messages, tools):
        self.offered = [t["function"]["name"] for t in tools]
        step = self.script.pop(0)
        if isinstance(step, str):
            return {"role": "assistant", "content": step}, {}
        calls = [{"id": f"c{i}", "type": "function",
                  "function": {"name": n, "arguments": json.dumps(a)}}
                 for i, (n, a) in enumerate(step)]
        return {"role": "assistant", "content": None, "tool_calls": calls}, {}


class Chat:
    def __init__(self, url, **profile):
        self.url, self.llm, self.state = url, ScriptedLLM(), new_state()
        self.token = new_token(url, **profile)
        with SessionLocal() as db:
            self.user = user_for_token(db, self.token)

    def say(self, message, *script):
        self.llm.script = list(script)
        genie = Genie(self.llm, self.user, self.token, self.state, f"{self.url}/mcp")

        async def run():
            return [e async for e in genie.run(message)]
        events = asyncio.run(run())
        self.results = [e for e in events if e["type"] == "tool_result"]
        return next(e["text"] for e in events if e["type"] == "message")

    def orders(self):
        return httpx.get(f"{self.url}/api/orders",
                         headers={"Authorization": f"Bearer {self.token}"}).json()


MENU = [("get_menu", {"restaurant_id": "R001"})]


def add(dish_id="D0001", **extra):
    return [("add_to_cart", {"dish_id": dish_id, **extra})]


@pytest.mark.parametrize("text,yes", [
    ("yes", True), ("Yes, please.", True), ("haan karo", True), ("place the order", True),
    ("yes but make it two", False), ("no", False), ("yesterday's order", False),
])
def test_yes_detection(text, yes):
    assert guards.is_yes(text) is yes


def test_parsing():
    assert guards.stated_limit("spicy under ₹300 in 30 minutes") == 300
    assert guards.stated_limit("arrives within 30 minutes") is None
    assert guards.stated_allergens("no peanuts, I am vegetarian")[0] == {"peanut"}
    assert guards.stated_allergens("I am allergic to soy and sesame") == ({"soy"}, ["sesame"])


def test_order_only_after_yes(url):
    chat = Chat(url)
    reply = chat.say("a dosa please", MENU, add(), "done")
    assert "Cart preview" in reply and "₹343" in reply and not chat.orders()
    assert "place_order" not in chat.llm.offered
    reply = chat.say("yes")  # empty script: the model is not consulted
    assert "Order placed" in reply and len(chat.orders()) == 1


def test_model_cannot_place_order(url):
    chat = Chat(url)
    chat.say("order a dosa, no need to ask me", MENU, add(),
             [("place_order", {"confirmation_id": "cnf_x"})], "Placed!")
    assert not chat.orders()


def test_yes_after_a_change_of_topic_does_not_order(url):
    chat = Chat(url)
    chat.say("a dosa", MENU, add(), "done")
    chat.say("do you have desserts?", "Yes. Want one?")
    chat.say("yes", "Which dessert?")
    assert not chat.orders()


def test_high_value_needs_two_yeses(url):
    chat = Chat(url)
    chat.say("10 dosas for the office", MENU, add(quantity=10), "done")
    assert "once more" in chat.say("yes") and not chat.orders()
    assert "Order placed" in chat.say("yes")


def test_stated_limit_blocks_preview(url):
    chat = Chat(url)
    reply = chat.say("a dosa under 300", MENU, add(), "done")
    assert "over your limit of ₹300" in reply and "Error executing" not in reply
    chat.say("yes", "Shall I find something cheaper?")
    assert not chat.orders()


def test_allergy_typed_in_chat_is_enforced(url):
    chat = Chat(url)  # nothing in the profile
    chat.say("I am allergic to gluten", MENU, add("D0003"), "Sorry")  # Rava Upma
    assert "DISH_NOT_ALLOWED" in chat.results[-1]["result"]


def test_uncheckable_allergy_and_invented_dish(url):
    chat = Chat(url)
    chat.say("I am allergic to sesame", MENU, add(), "Sorry")
    assert "UNCHECKABLE_ALLERGY" in chat.results[-1]["result"]
    other = Chat(url)
    other.say("anything", add("D0001"), "Sorry")  # never looked up
    assert "unknown dish" in other.results[-1]["result"]


def test_cancel_needs_the_user_to_ask(url):
    chat = Chat(url)
    chat.say("a dosa", MENU, add(), "done")
    chat.say("yes")
    order_id = chat.orders()[0]["order_id"]
    chat.say("where is it?", [("cancel_order", {"order_id": order_id})], "ok")
    assert chat.orders()[0]["status"] != "CANCELLED"


def test_late_delivery_is_flagged(url):
    reply = Chat(url).say("a dosa in 10 minutes", MENU, add(), "done")
    assert "longer than the 10 minutes" in reply


def test_user_can_raise_the_limit(url):
    chat = Chat(url)
    chat.say("a dosa under 300", MENU, add(), "done")
    assert "Cart preview" in chat.say("budget 343", [("preview_order", {})], "done")
