---
status: pending
parallel: true
depends_on: []
---

## Goal
Write a hand history logger that appends one JSON line per decision to `logs/hands.jsonl`, capturing the full turn context and the action taken — enabling the Observe step of the improvement loop.

## Scope
- Create: `poker/logger.py` — exports `log_decision(msg: dict, action: dict)` that appends a JSON line to `logs/hands.jsonl`; creates `logs/` if absent
- Modify: `poker/client.py` — call `log_decision(msg, action)` in `_handle()` immediately after every `turn` action is sent
- Create: `tests/test_logger.py` — assert that calling `log_decision` writes a parseable JSON line containing `turn_id`, `action`, `hole_cards`, and `street`

## Acceptance criteria
- After one `log_decision` call, `logs/hands.jsonl` contains exactly one valid JSON line
- Each line includes keys: `timestamp`, `street`, `hole_cards`, `community`, `pot`, `to_call`, `action`, `amount`, `turn_id`
- `pytest tests/test_logger.py -v` passes (uses `tmp_path` fixture, does not write to real `logs/`)
- `pytest -v` full suite still passes
- `logs/` is added to `.gitignore` so hand histories are not committed
