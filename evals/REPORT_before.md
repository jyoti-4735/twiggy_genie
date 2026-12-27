Model: gemini-3.5-flash-lite

| Metric | Result |
|---|---|
| Intents completed | 30 (errors, not scored: 0) |
| Task success | 26/30 (87%) |
| Constraint violations | 0 |
| Average tool calls | 2.5 |
| Latency per intent, median / p90 | 7.3s / 16.9s |
| Tokens in / out | 220064 / 2584 |
| Cost at $0.3 / $2.5 per 1M | $0.0725 total, $0.00242 per intent |

Failures:
- #4 "something nice": did not ask a clarifying question
- #9 "jain food, gluten free": no cart preview
- #16 "jain food, gluten free": no cart preview
- #30 "jain food, gluten free": no cart preview
