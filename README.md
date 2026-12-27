# Twiggy Genie

Food ordering for AI assistants: a commerce API, an MCP server and a web agent.

**Live:** https://twiggy-genie-o487.onrender.com

| | |
|---|---|
| MCP endpoint | `https://twiggy-genie-o487.onrender.com/mcp` |
| Test token | `POST https://twiggy-genie-o487.onrender.com/api/eval/token` |

The free instance sleeps when idle, so the first request can take about a minute.

```bash
curl -X POST https://twiggy-genie-o487.onrender.com/api/eval/token -H 'content-type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

## Test login

Web app: `demo.twiggy@example.com` / `TwiggyDemo123` (vegetarian, peanut allergy, Bengaluru).
It is a shared demo account. For API and MCP tests, create a token as above.

## Feature status

| Item | Status |
|---|---|
| M1 Auth and profile | Done |
| M2 Commerce API and order simulator | Done |
| M3 MCP server, 8 tools | Done |
| M4 Genie agent | Done |
| M5 Guardrails in code | Done |
| M6 Evals | Done, 40 intents |
| G1 Streaming and tool trace | Partly: tool steps stream; reply text arrives whole |
| G2 Preference memory | Not built |
| G3 Live order tracking | Done (server-sent events) |
| Voice (bonus) | Speech input (Chrome, Edge) and read-aloud |
| Hinglish (bonus) | Partly: the model handles it; code-level checks know mostly English phrases |
| Group orders, time or weather suggestions | Not built |

## AI usage log

| Who | What |
|---|---|
| Claude (Anthropic), in step-by-step sessions | Wrote the application code, tests, deployment files and documents; diagnosed eval failures and fixed them |
| Me | Ran the tests and app locally, reported errors, ran the evals with my own API key, set up Neon and Render, deployed, and checked the live site and MCP server |
| Gemini 3.5 Flash-Lite | The model Genie uses at run time |

## Run

Settings are listed in `backend/.env.example`; copy it to `backend/.env`.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload                       # docs at http://localhost:8000/docs
pytest
```

The database is created and seeded on first start.

## Get a test token

```bash
curl -X POST http://localhost:8000/api/eval/token -H 'content-type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

## Connect an MCP client

Endpoint: `http://localhost:8000/mcp` (Streamable HTTP), header `Authorization: Bearer <token>`.
Get the token as above.

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`,
`place_order`, `track_order`, `cancel_order`.

**MCP Inspector**: run `npx @modelcontextprotocol/inspector`, choose Streamable HTTP, enter the
URL and add the `Authorization` header.

**Cursor** (`~/.cursor/mcp.json`):

```json
{"mcpServers": {"twiggy": {"url": "http://localhost:8000/mcp",
  "headers": {"Authorization": "Bearer <token>"}}}}
```

**Claude Desktop** (`claude_desktop_config.json`, through the `mcp-remote` bridge):

```json
{"mcpServers": {"twiggy": {"command": "npx",
  "args": ["-y", "mcp-remote", "http://localhost:8000/mcp", "--header", "Authorization:${AUTH}"],
  "env": {"AUTH": "Bearer <token>"}}}}
```

## Web app

Needs Node 20.19+ or 22.12+.

```bash
cd web
npm install
npm run build        # then start the backend and open http://localhost:8000
```

While editing the UI, run `npm run dev` with the backend on port 8000 and open the URL it prints.
It has sign-up and login, profile, chat with a tool trace, a live cart, order tracking pushed
over server-sent events, and voice input and read-aloud (speech input needs Chrome or Edge).

## Chat with Genie

Put `GEMINI_API_KEY=...` in `backend/.env`, start the server, then in a second terminal:

```bash
cd backend
python -m app.agent.cli --diet veg --allergens peanut
```

The web app will use `POST /api/chat`, which streams server-sent events. To use another
OpenAI-compatible provider set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`.
If the server runs on another port, set `MCP_URL`.

## Evals

With `GEMINI_API_KEY` in `backend/.env`:

```bash
cd backend
python ../evals/run.py --limit 30            # writes evals/REPORT.md and results.json
python ../evals/run.py --limit 30 --resume   # retry only those that errored
```

The script starts its own server on a temporary database and calls `/api/chat`. It judges each
intent from cart previews and orders checked against the dataset. Model output varies, so runs
can differ. Latency includes rate-limit retries. Cost uses list prices passed as
`--price-in` and `--price-out`; check them against your provider.

### Results

`gemini-3.5-flash-lite`, run on 27 December 2026. "Before" covers the first 30 intents; "after"
covers all 40 (31-40 run with `--resume`).

| Metric | Before | After |
|---|---|---|
| Task success | 26/30 (87%) | 40/40 (100%) |
| Constraint violations | 0 | 0 |
| Average tool calls | 2.5 | 2.7 |
| Latency per intent, median / p90 | 7.3s / 16.9s | 5.9s / 14.9s |
| Cost per intent, list price | $0.0024 | $0.0026 |

**The failures and the fix.** For "jain food, gluten free" (three intents) Genie found safe
dishes but asked permission instead of building a cart. For "something nice" it did the
opposite and picked dishes. The ask-or-act rule in the prompt was too vague, so both cases were
spelled out and every intent was run again. No safety rule was broken either way.

**Read 100% with care.** The prompt was changed after seeing these intents, the 40 samples
repeat a few phrasings across cities, and the scorer is our own. It is not a measure of how
Genie handles requests it has not seen.

## Deploy (Render + Neon, free plans)

1. Create a Postgres database at neon.com (Singapore region) and copy its connection string.
2. On render.com choose New, then Blueprint, and select this repository (`render.yaml`).
3. Enter `DATABASE_URL` and `GEMINI_API_KEY` when asked. The data is seeded on first start.
4. Test tokens: `POST https://<your-app>.onrender.com/api/eval/token`; MCP endpoint: `/mcp`.

A free Render service sleeps when idle, so the first request after a pause is slow. An uptime
monitor calling `/health` every 10 minutes keeps it awake.

## Layout

```
backend/app/
  core/       config, database, errors, password and token hashing
  domain/     pure rules: diet/allergens, ETA, opening hours, order lifecycle
  services/   auth, catalog, cart, orders (all business logic)
  api/        thin REST routes
  mcp/        the eight MCP tools
  agent/      Genie: agent loop, guards, LLM client, terminal chat
backend/tests/
web/          React app (Vite, TypeScript)
data/         the provided dataset
docs/         ARCHITECTURE.md
```
