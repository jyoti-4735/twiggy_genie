"""Terminal chat against a running server:  python -m app.agent.cli --diet veg --allergens peanut"""
import argparse
import json

import httpx


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--diet", default="veg", choices=["veg", "jain", "eggetarian", "nonveg"])
    parser.add_argument("--allergens", nargs="*", default=[])
    parser.add_argument("--city", default="Bengaluru")
    args = parser.parse_args()
    res = httpx.post(f"{args.url}/api/eval/token", json={
        "diet": args.diet, "allergens": args.allergens, "city": args.city, "budget": 500})
    res.raise_for_status()
    headers = {"Authorization": f"Bearer {res.json()['token']}"}
    print("Genie is ready. Ctrl+C to quit.")
    while True:
        try:
            message = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            return
        if not message:
            continue
        with httpx.stream("POST", f"{args.url}/api/chat", headers=headers,
                          json={"message": message}, timeout=180) as stream:
            for line in stream.iter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                if event["type"] == "tool_call":
                    print(f"  -> {event['name']} {json.dumps(event['args'])}")
                elif event["type"] == "tool_result" and not event["ok"]:
                    print(f"  !! {event['result']}")
                elif event["type"] in ("message", "error"):
                    print(f"\nGenie: {event['text']}")


if __name__ == "__main__":
    main()
