# Twiggy Genie

Food ordering for AI assistants: a commerce API, an MCP server and a web agent.

| Step | Status |
|---|---|
| 1. Commerce API, auth, safety rules | Done |
| 2. MCP server (`/mcp`) | Done |
| 3. Genie agent | Done |
| 4. Web app | Next |
| 5. Evals | - |
| 6. Deployment and bonus | - |

## Run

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

## Chat with Genie

Put `GEMINI_API_KEY=...` in `backend/.env`, start the server, then in a second terminal:

```bash
cd backend
python -m app.agent.cli --diet veg --allergens peanut
```

The web app will use `POST /api/chat`, which streams server-sent events. To use another
OpenAI-compatible provider set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`.
If the server runs on another port, set `MCP_URL`.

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
data/         the provided dataset
docs/         ARCHITECTURE.md
```
