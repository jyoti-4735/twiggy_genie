# Architecture

```
REST routes ─┐
MCP tools   ─┼─> services ─> domain rules ─> database
Genie agent ─┘   (agent reaches services only through MCP tools)
```

Rules live in `services/` and `domain/`, so no entry point can skip them.

## Decisions

**The confirmation id is server state, not a prompt instruction.** `preview_order` stores
a row bound to the user, with a hash of items, quantities, prices and address. `place_order`
rejects it if unknown, another user's, used, expired, or if the hash no longer matches.
Safety checks run again at that moment. The row is claimed with a conditional `UPDATE`,
so two concurrent calls create one order.

**What the id does not prove.** It proves a preview happened for this exact cart, not that
a human said yes: an external MCP client's model can call both tools in a row. The same
applies to `confirm_high_value`. Genie will enforce the human "yes" in its own code (step 3).

**Safety fails closed.** An allergen we cannot check is rejected. Cart, preview and place
all call the same rule.

**Injected restaurant text.** Instruction-like sentences are stripped from descriptions.
The regex is only a second layer: no ordering tool can change the address or skip the
confirmation.

**Tokens** are random and stored only as SHA-256 hashes; passwords use scrypt.

**Status simulator.** Status is computed from elapsed time, so it needs no worker and
survives restarts.

## Assumptions

- Orders are delivered only within the user's city.
- A cart holds one restaurant.
- "Under ₹300" means the cart total; there are no fees or taxes.
- With no address, the user is at the average location of the city's restaurants.
- `is_open: false` always blocks orders. `open_hours` is checked only when
  `ENFORCE_OPEN_HOURS=true`, so tests do not fail at night.
- `/api/eval/token` is public because the test contract requires it;
  `ENABLE_EVAL_ENDPOINT=false` turns it off.
