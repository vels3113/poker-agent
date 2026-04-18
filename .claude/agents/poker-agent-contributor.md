---
name: poker-agent-contributor
description: Use when contributing to, debugging, or extending the poker-agent codebase — covers env setup, module map, key APIs, no-global-state rule, WebSocket protocol, task-file convention, and which files don't exist yet
---

# Poker Agent Contributor Guide

## Environment

```bash
uv venv venv
source venv/bin/activate
uv pip install -r requirements.txt -r requirements-dev.txt
```

## Test Commands

```bash
pytest -v                                          # all tests
pytest tests/test_evaluator.py -v                 # one file
pytest tests/test_strategy.py::test_fold_terrible_hand_big_bet -v  # one test
```

## Module Map

| File | Purpose |
|------|---------|
| `poker/evaluator.py` | `preflop_strength(cards)` → 0–1 float; `hand_rank_percentile(hole, board)` → 0–1 postflop equity |
| `poker/strategy.py` | `decide(msg) -> dict` — pure fold/call/raise logic; no side effects |
| `poker/client.py` | `PokerClient` — WebSocket connect, `_register()`, exponential-backoff reconnect |
| `bot.py` | CLI entry point (`--team`, `--invite`, `--url`) |
| `tests/` | pytest unit tests; async tests use `pytest-asyncio` |

## Key APIs

```python
from poker.evaluator import preflop_strength, hand_rank_percentile

# Preflop: 2 cards → float 0–1
strength = preflop_strength(["Ah", "As"])   # ~1.0 (AA)
strength = preflop_strength(["7h", "2c"])   # ~0.12 (trash)

# Postflop: hole + community → percentile 0–1
pct = hand_rank_percentile(["Ah", "Kh"], ["Qh", "Jh", "Th"])
```

Card format: rank + suit lowercase — `"Ah"` (ace of hearts), `"Td"` (ten of diamonds). Suits: `h c d s`.

## `decide(msg)` Message Shape

```python
# msg keys available inside decide()
msg["hole_cards"]    # list[str] — e.g. ["Ah", "Kd"]
msg["community"]     # list[str] — 0, 3, 4, or 5 cards
msg["pot"]           # int — current pot size
msg["stack"]         # int — your remaining chips
msg["to_call"]       # int — chips to call (0 = free check)
msg["min_raise"]     # int — minimum total raise-to amount
msg["turn_id"]       # int — must echo back in action reply

# Return dict
{"type": "action", "turn_id": msg["turn_id"], "action": "fold", "amount": 0}
```

## Iron Rule: No Global State

All state flows through function arguments or `self.*` on `PokerClient`. Never module-level mutable variables.

**OK** (immutable module-level constants):
```python
_evaluator = Evaluator()      # singleton, immutable
_PREFLOP_RANKS = {...}        # read-only lookup table
```

**Forbidden**:
```python
_current_token = None         # mutable global — violates the rule
_hole_cards = []              # same
```

`decide()` in `strategy.py` must remain pure: same inputs → same output, zero side effects.

## WebSocket Protocol

Server: `ws://host:9000`

```
connect → send register → receive registered (save token) → receive turn → send action (within 5s)
```

```python
# Register (include token on reconnect)
{"type": "register", "team": "TeamName", "invite": "POKER-XXXX"}
{"type": "register", "team": "TeamName", "invite": "POKER-XXXX", "token": "<saved>"}

# Action reply — turn_id must match exactly
{"type": "action", "turn_id": <id>, "action": "fold|check|call|raise", "amount": <int>}
```

- `to_call: 0` → you may check
- `amount` for raise = total raise-to value (not delta), must be `>= min_raise`
- Full message reference: `ws-bot-guide (1).md`

## Task File Convention

Pending work lives in `.claude/tasks/YYYY-MM-DD-<slug>.md`:

```markdown
---
status: pending | in-progress | done
parallel: true | false
depends_on: []
---
## Goal / Scope / Acceptance criteria
```

At session start: glob `.claude/tasks/*.md`, read pending tasks, dispatch `parallel: true` tasks as parallel agents (see `superpowers:dispatching-parallel-agents`), queue the rest.

## Strategy Invariants (from code review)

These constraints are load-bearing — don't break them silently:

- **`valid_actions` must be consulted** before any raise. Parse with `{a.split()[0] for a in msg["valid_actions"]}` and fall back to check/call if "raise" is not permitted.
- **Call amount is capped to stack**: always `min(to_call, stack)` — never send more chips than you have.
- **`decide()` errors are caught in `_handle()`**: a crash in strategy must log and skip (let the server timeout auto-fold), not tear down the WebSocket connection.
- **Pot-odds formula**: `to_call / (pot + to_call)` — guard with `if (pot + to_call) > 0 else 0.0`.
- **`_PREFLOP_RANKS` keys are single rank chars** (e.g. `"A"`, `"K"`); pocket pairs detected with `if r1 == r2` before the table lookup.

## Test Suite

12 tests across 3 files. Run with `pytest -v` (scoped to `tests/` via `pytest.ini`).

```
tests/test_evaluator.py   4 tests  — preflop strength, hand rank
tests/test_strategy.py    5 tests  — fold/call/raise/check/value-bet
tests/test_client.py      3 tests  — register, token save, reconnect
```

`pytest.ini` sets `asyncio_mode = strict` — all async tests need `@pytest.mark.asyncio`.

## Planned Next Enhancements

1. LLM decision layer (`--llm` flag) wrapping `decide()` with a Claude API call — use `claude-api` skill
2. `poker/tracker.py` — opponent VPIP/aggression stats from `round_end` and `event` messages
3. `poker/ranges.py` — position-aware preflop ranges (tighter UTG, looser BTN)

Implementation plan: `docs/plans/2026-04-18-poker-bot-rule-based.md`
