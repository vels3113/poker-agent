---
status: pending
parallel: true
depends_on: []
---

## Goal
Add an optional `--llm` flag to `bot.py` that wraps `decide()` with a Claude API call for complex postflop spots, falling back to the rule-based decision on API error.

## Scope
- Create: `poker/llm_decide.py` — exports `llm_decide(msg: dict) -> dict`; calls `anthropic.Anthropic().messages.create()` with the turn context; returns a valid action dict
- Modify: `bot.py` — add `--llm` argparse flag; pass it through to `PokerClient`
- Modify: `poker/client.py` — accept `use_llm: bool = False` on `__init__`; in `_handle()`, call `llm_decide(msg)` instead of `decide(msg)` when `use_llm=True`, with `decide(msg)` as the fallback
- Create: `tests/test_llm_decide.py` — mock the Anthropic client; assert valid action dict is returned; assert fallback triggers on API exception

## Acceptance criteria
- `python bot.py --team X --invite POKER-TEST --llm --help` exits cleanly
- `llm_decide()` returns `{"type": "action", "turn_id": <id>, "action": "fold|check|call|raise", "amount": <int>}`
- On any `anthropic.APIError`, `llm_decide()` re-raises so `_handle()` can catch it and fall back to `decide()`
- `pytest tests/test_llm_decide.py -v` passes (Anthropic client mocked, no real API calls)
- `pytest -v` full suite still passes
- Prompt caching headers (`cache_control`) used on the system prompt to reduce cost on repeated calls
