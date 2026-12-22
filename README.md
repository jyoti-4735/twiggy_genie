# Twiggy Genie

Food ordering for AI assistants: a commerce API, an MCP server and a web agent.

| Step | Status |
|---|---|
| 1. Commerce API, auth, safety rules | Done |
| 2. MCP server (`/mcp`) | Next |
| 3. Genie agent | - |
| 4. Web app | - |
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

## Layout

```
backend/app/
  core/       config, database, errors, password and token hashing
  domain/     pure rules: diet/allergens, ETA, opening hours, order lifecycle
  services/   auth, catalog, cart, orders (all business logic)
  api/        thin REST routes
backend/tests/
data/         the provided dataset
docs/         ARCHITECTURE.md
```
