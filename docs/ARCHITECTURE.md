# Architecture

```mermaid
flowchart LR
  Web[React web app] -->|REST and SSE| API[FastAPI]
  Client[MCP client: Claude, Cursor, Inspector] -->|/mcp with bearer token| MCP[MCP tools]
  API --> Genie[Genie agent]
  Genie -->|/mcp| MCP
  Genie -->|tool calling| LLM[Gemini]
  API --> Services[Services and domain rules]
  MCP --> Services
  Services --> DB[(Postgres on Neon, SQLite locally)]
```

Rules live in `services/` and `domain/`, so no entry point can skip them.

## Data model

```mermaid
erDiagram
  users ||--o{ api_tokens : has
  users ||--o{ cart_items : has
  users ||--o{ confirmations : has
  users ||--o{ orders : places
  users ||--o| chat_sessions : has
  restaurants ||--o{ dishes : serves
  dishes ||--o{ cart_items : in
  restaurants ||--o{ orders : receives
  orders ||--|{ order_items : contains
```

- Every cart, confirmation, order and chat row carries a `user_id`, which comes from the token.
- `order_items` copies name and price, so history does not change when a menu does.
- A cart is its `cart_items`; the one-restaurant rule is enforced in the service.

## Trade-offs

| Choice | Gain | Cost |
|---|---|---|
| Opaque tokens, hashed, not JWT | Can be revoked; simple | A database read per request |
| Status computed from time | No worker; survives restarts | Not event-driven |
| One service for API, MCP and web | One deploy, no CORS | Parts cannot scale separately |
| Pattern matching for chat restrictions | Predictable and testable | Misses unusual phrasing |
| `create_all`, no migrations | Less setup | Schema changes need manual work |

## Decisions

**The confirmation id is server state, not a prompt instruction.** `preview_order` stores
a row bound to the user, with a hash of items, quantities, prices and address. `place_order`
rejects it if unknown, another user's, used, expired, or if the hash no longer matches.
Safety checks run again at that moment. The row is claimed with a conditional `UPDATE`,
so two concurrent calls create one order.

**What the id does not prove.** It proves a preview happened for this exact cart, not that
a human said yes: an external MCP client's model can call both tools in a row. The same
applies to `confirm_high_value`. Genie enforces the human "yes" in its own code (below).

**Safety fails closed.** An allergen we cannot check is rejected. Cart, preview and place
all call the same rule.

**Injected restaurant text.** Instruction-like sentences are stripped from descriptions.
The regex is only a second layer: no ordering tool can change the address or skip the
confirmation.

**Tokens** are random and stored only as SHA-256 hashes; passwords use scrypt.

**Status simulator.** Status is computed from elapsed time, so it needs no worker and
survives restarts.

**MCP.** Mounted in the same app at `/mcp`, stateless with JSON responses, so there is no
session to lose on restart. The user comes only from the bearer token; no tool accepts a user
id or an address. Rule failures return as tool errors with a code (`DISH_NOT_ALLOWED: ...`),
so the model can read them and recover. These are static bearer tokens, not an OAuth flow.
DNS-rebinding protection is off because every request must carry a token.

## Genie

The model picks tools; code decides what is allowed.

- **Ordering:** `place_order` is not in the model's tool list. After a preview, code stores the
  confirmation id and writes the preview text. Only a message that is wholly a "yes" places it.
  Any other message withdraws the offer. Above ₹2,000 it takes two.
- **Chat restrictions:** price limit, delivery time, allergies and diet are read from the user's
  words by pattern matching and applied to tool calls. An allergy we cannot check blocks ordering.
- **Dish ids** must come from a search or menu result in the conversation.
- **`cancel_order`** runs only if the message says "cancel"; `replace_cart` only after the user
  has been told about the other restaurant.
- **Ask or act:** this is the one judgement left to the model, by a prompt rule: ask only when
  there is nothing to search for or nothing to refer to.
- **Limits of this:** the patterns understand common English phrasing and a few Hinglish
  words. Other wording relies on the model and on the profile rules enforced by the server.

## Web app

React, built to static files and served by the same FastAPI service, so there is one thing to
deploy and no CORS. Chat and order status are server-sent events read with `fetch`, because
`EventSource` cannot send a bearer token. Tool calls stream as they happen; the reply text
arrives whole. The confirm button just sends "yes", so it goes through the same code gate.
The token is kept in `localStorage`: simple, but readable by any injected script. React escapes
all text and the app loads no third-party scripts.

## Evals

The scorer has its own copy of the diet and allergen rule, so a bug in the app's rule cannot
hide itself. Where the dataset has nothing that satisfies a request (for example, no biryani at
any open restaurant in Delhi), the correct result is a reply with no cart.

## Deployment

One Docker service serves the API, MCP and web app; Postgres is external, so restarts lose no
data. `/api/eval/token` and sign-up are open and there is no rate limit, so anyone with the URL
can use up the model quota. A real launch needs per-user and per-IP limits.

## Assumptions

- Orders are delivered only within the user's city.
- A cart holds one restaurant.
- "Under ₹300" means the cart total; there are no fees or taxes.
- With no address, the user is at the average location of the city's restaurants.
- `is_open: false` always blocks orders. `open_hours` is checked only when
  `ENFORCE_OPEN_HOURS=true`, so tests do not fail at night.
- `/api/eval/token` is public because the test contract requires it;
  `ENABLE_EVAL_ENDPOINT=false` turns it off.
