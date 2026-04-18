# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Use skills defined in .claude/agents

## Project Overview

This is a rule-based WebSocket poker bot that connects to a tournament dealer server, evaluates hand strength, and makes decisions based on pot odds and hand-ranking heuristics. The project is being built according to the plan in `docs/plans/2026-04-18-poker-bot-rule-based.md`.

## Environment Setup

```bash
uv venv venv
source venv/bin/activate
uv pip install -r requirements.txt -r requirements-dev.txt
```

## Common Commands

```bash
# Run all tests
pytest -v

# Run a single test file
pytest tests/test_evaluator.py -v

# Run a single test by name
pytest tests/test_strategy.py::test_fold_terrible_hand_big_bet -v

# Run the bot
python bot.py --team YourTeamName --invite POKER-XXXX --url ws://host:9000
```

## Architecture

The planned module layout (some may not exist yet — see implementation plan):

- `bot.py` — entry point; argparse CLI (`--team`, `--invite`, `--url`); calls `PokerClient.run()`
- `poker/evaluator.py` — wraps the `treys` library; exposes `preflop_strength()` (0–1 float from a rank table + suited bonus) and `hand_rank_percentile()` (0–1 postflop equity)
- `poker/strategy.py` — pure `decide(msg) -> dict` function; uses pot odds vs. hand strength threshold to choose fold/call/raise; no side effects, no global state
- `poker/client.py` — `PokerClient` class; handles WebSocket connect, `_register()` (sends team/invite/token), exponential-backoff reconnect, and dispatches each incoming message to `_handle()` which calls `decide()` on `turn` messages
- `tests/` — pytest unit tests for each module; async tests use `pytest-asyncio`

**Key design rule:** no global state — all state (hole cards, token, etc.) is passed through function arguments or stored as instance attributes on `PokerClient`.

## WebSocket Protocol

The dealer server runs at `ws://host:9000`. Full message reference is in `ws-bot-guide (1).md`.

Critical details:
- On connect, send `{"type": "register", "team": "...", "invite": "POKER-XXXX"}` (include `"token"` for reconnect)
- Reply to every `turn` message within **5 seconds** with `{"type": "action", "turn_id": <id>, "action": "fold|check|call|raise", "amount": <int>}`
- `turn_id` must match exactly — stale IDs are rejected
- `to_call: 0` means you can check; raise `amount` is the total raise-to value (not a delta), must be >= `min_raise`

## Card Format

Cards use `treys` notation: rank + suit lowercase, e.g. `"Ah"` (ace of hearts), `"Td"` (ten of diamonds). Suits: `h c d s`.

## Planned Next Enhancements (from implementation plan)

1. LLM decision layer (`--llm` flag) wrapping `decide()` with a Claude API call
2. Opponent tracking (`poker/tracker.py`) using `round_end` and `event` messages
3. Position-aware preflop ranges (`poker/ranges.py`)
