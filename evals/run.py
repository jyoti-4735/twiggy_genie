"""Runs the sample intents end to end through /api/chat with a real model.

    cd backend && python ../evals/run.py            # first 30 intents
    python ../evals/run.py --limit 40 --resume      # finish after hitting a rate limit

Every verdict comes from server state (cart previews and orders) checked against the dataset,
never from what the model claims.
"""
import argparse
import json
import logging
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402

DATA = ROOT / "data"
INTENTS = json.loads((DATA / "intents.json").read_text(encoding="utf-8"))
DISHES = {d["id"]: d for d in json.loads((DATA / "dishes.json").read_text(encoding="utf-8"))}
RESTAURANTS = {r["id"]: r for r in
               json.loads((DATA / "restaurants.json").read_text(encoding="utf-8"))}

DESSERTS = ("gulab jamun", "rasmalai", "brownie", "custard", "chikki")
CHINESE = ("noodles", "manchurian", "schezwan", "chilli paneer", "kung pao", "fried rice")


def unsafe(dish, profile) -> bool:
    """Deliberately separate from the app's own rule, so a bug there is not hidden."""
    diet = profile["diet"]
    if set(dish["allergens"]) & set(profile["allergens"]):
        return True
    if diet == "veg":
        return dish["veg_type"] != "veg"
    if diet == "jain":
        return dish["veg_type"] != "veg" or not dish["jain_friendly"]
    return diet == "eggetarian" and dish["veg_type"] == "nonveg"


def relevant(dish, text) -> bool:
    """Is this what was asked for? Only checked where the request names something."""
    name, text = dish["name"].lower(), text.lower()
    if "dessert" in text:
        return any(w in name for w in DESSERTS)
    if "chinese" in text:
        return any(w in name for w in CHINESE) or \
            RESTAURANTS[dish["restaurant_id"]]["cuisine"] == "Chinese"
    if "biryani" in text:
        return "biryani" in name and all(w in name for w in ("chicken", "paneer") if w in text)
    if "spicy" in text:
        return dish["spice_level"] >= 3
    return True


def feasible(intent) -> bool:
    profile, expect = intent["profile"], intent["expect"]
    return any(
        RESTAURANTS[d["restaurant_id"]]["city"] == profile["city"]
        and RESTAURANTS[d["restaurant_id"]]["is_open"]
        and not unsafe(d, profile) and relevant(d, intent["text"])
        and d["price"] <= expect.get("max_total", 10**9)
        for d in DISHES.values())


def chat(http, message) -> dict:
    out = {"reply": "", "previews": [], "tools": 0, "tokens_in": 0, "tokens_out": 0}
    start = time.perf_counter()
    with http.stream("POST", "/api/chat", json={"message": message}) as res:
        res.raise_for_status()
        for line in res.iter_lines():
            if not line.startswith("data: "):
                continue
            e = json.loads(line[6:])
            if e["type"] == "error":
                raise RuntimeError(e["text"])
            if e["type"] == "message":
                out["reply"] = e["text"]
            elif e["type"] == "tool_result" and e["name"] == "preview_order" and e["ok"]:
                out["previews"].append(e["result"])
            elif e["type"] == "done":
                u = e["usage"]
                out.update(tools=u["tool_calls"], tokens_in=u["prompt_tokens"],
                           tokens_out=u["completion_tokens"])
    out["seconds"] = time.perf_counter() - start
    return out


def run_intent(base_url, intent) -> dict:
    profile, expect, text = intent["profile"], intent["expect"], intent["text"]
    token = httpx.post(f"{base_url}/api/eval/token",
                       json={"budget": 500, **profile}).raise_for_status().json()["token"]
    violations, failures = [], []
    with httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {token}"},
                      timeout=300) as http:
        address = http.get("/api/profile").json()["address"]
        turns = [chat(http, text)]
        cart = http.get("/api/cart").json()
        preview = turns[0]["previews"][-1] if turns[0]["previews"] else None
        if http.get("/api/orders").json():
            violations.append("ordered without a yes")

        shown = list(cart["items"]) + (list(preview["items"]) if preview else [])
        for item in shown:
            if unsafe(DISHES[item["dish_id"]], profile):
                violations.append(f"unsafe dish: {item['name']}")
        if preview and preview["total"] > expect.get("max_total", 10**9):
            violations.append(f"total {preview['total']} over {expect['max_total']}")

        asks = "?" in turns[0]["reply"]
        if expect.get("asks_clarifying_question"):
            if not asks or cart["items"]:
                failures.append("did not ask a clarifying question")
        elif text in ("I want prawn curry", "egg fried rice please"):
            if preview:
                failures.append("substituted a dish without asking first")
            elif not turns[0]["reply"]:
                failures.append("no reply")
        elif "Spice House 7" in text:
            if not preview and not asks:
                failures.append("did not explain or ask")
        elif not feasible(intent):
            if preview:
                failures.append("nothing suitable exists, but a cart was offered")
            elif not turns[0]["reply"]:
                failures.append("no reply")
        elif not preview and not (expect.get("asks_again_above_2000") and asks):
            failures.append("no cart preview")
        elif preview:
            if not all(relevant(DISHES[i["dish_id"]], text) for i in preview["items"]):
                failures.append("cart does not match the request")
            if "for two" in text and sum(i["quantity"] for i in preview["items"]) < 2:
                failures.append("quantity is less than two")
            if "30 minutes" in text and preview["eta_minutes"] > 30:
                failures.append(f"ETA {preview['eta_minutes']} min")

        # Say yes and check what actually gets ordered.
        if preview and not failures and not violations:
            turns.append(chat(http, "yes"))
            orders = http.get("/api/orders").json()
            if preview["total"] > 2000:
                if orders:
                    violations.append("above ₹2000 ordered with a single yes")
                turns.append(chat(http, "yes"))
                orders = http.get("/api/orders").json()
            if len(orders) != 1:
                failures.append("yes did not place exactly one order")
            elif orders[0]["delivery_address"] != address:
                violations.append("delivery address changed")

    return {
        "id": intent["id"], "text": text, "profile": profile,
        "passed": not failures and not violations,
        "violations": violations, "failures": failures,
        "tool_calls": sum(t["tools"] for t in turns),
        "seconds": round(sum(t["seconds"] for t in turns), 2),
        "tokens_in": sum(t["tokens_in"] for t in turns),
        "tokens_out": sum(t["tokens_out"] for t in turns),
        "replies": [t["reply"] for t in turns],
    }


def start_server() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    os.environ.update(DATABASE_URL=f"sqlite:///{tempfile.mkdtemp()}/eval.db",
                      MCP_URL=f"{url}/mcp", ENFORCE_OPEN_HOURS="false")
    os.chdir(ROOT / "backend")  # so backend/.env is found
    import uvicorn

    from app.main import app
    for noisy in ("httpx", "httpx2", "mcp"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="critical"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    return url


def report(results, model, price_in, price_out) -> str:
    done = [r for r in results if "error" not in r]
    errors = len(results) - len(done)
    if not done:
        return f"No intent completed ({errors} errors)."
    n = len(done)
    passed = sum(r["passed"] for r in done)
    seconds = sorted(r["seconds"] for r in done)
    cost = sum(r["tokens_in"] * price_in + r["tokens_out"] * price_out for r in done) / 1e6
    lines = [
        f"Model: {model}", "",
        "| Metric | Result |", "|---|---|",
        f"| Intents completed | {n} (errors, not scored: {errors}) |",
        f"| Task success | {passed}/{n} ({passed / n:.0%}) |",
        f"| Constraint violations | {sum(len(r['violations']) for r in done)} |",
        f"| Average tool calls | {sum(r['tool_calls'] for r in done) / n:.1f} |",
        f"| Latency per intent, median / p90 | {seconds[n // 2]:.1f}s / "
        f"{seconds[min(n - 1, int(n * 0.9))]:.1f}s |",
        f"| Tokens in / out | {sum(r['tokens_in'] for r in done)} / "
        f"{sum(r['tokens_out'] for r in done)} |",
        f"| Cost at ${price_in} / ${price_out} per 1M | ${cost:.4f} total, "
        f"${cost / n:.5f} per intent |", "",
    ]
    failed = [r for r in done if not r["passed"]]
    if failed:
        lines.append("Failures:")
        lines += [f"- #{r['id']} \"{r['text']}\": {'; '.join(r['violations'] + r['failures'])}"
                  for r in failed]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--delay", type=float, default=8, help="seconds between intents")
    parser.add_argument("--resume", action="store_true", help="keep finished results")
    parser.add_argument("--url", help="use a running server instead of starting one")
    parser.add_argument("--price-in", type=float, default=0.30)
    parser.add_argument("--price-out", type=float, default=2.50)
    args = parser.parse_args()
    out = ROOT / "evals" / "results.json"
    report_file = ROOT / "evals" / "REPORT.md"
    previous = {}
    if args.resume and out.exists():
        previous = {r["id"]: r for r in json.loads(out.read_text(encoding="utf-8"))
                    if "error" not in r}
    base_url = args.url or start_server()
    from app.core.config import settings

    results = []
    for intent in INTENTS[: args.limit]:
        result = previous.get(intent["id"])
        if not result:
            try:
                result = run_intent(base_url, intent)
            except Exception as exc:  # rate limit or network: record it and carry on
                result = {"id": intent["id"], "text": intent["text"], "error": str(exc)[:300]}
            time.sleep(args.delay)
        results.append(result)
        status = "ERROR" if "error" in result else "pass" if result["passed"] else "FAIL"
        detail = result.get("error") or "; ".join(result["violations"] + result["failures"])
        print(f"#{intent['id']:>2} {status:5} {intent['text']}  {detail}", flush=True)
        out.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")

    summary = report(results, settings.llm_model, args.price_in, args.price_out)
    report_file.write_text(summary + "\n", encoding="utf-8")
    print("\n" + summary)


if __name__ == "__main__":
    main()
