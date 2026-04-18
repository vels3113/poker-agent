---
status: done
parallel: true
depends_on: []
---

## Goal
Implement the three core poker bot modules: evaluator, strategy, and client.

## Scope
- `poker/evaluator.py` — preflop_strength(), hand_rank_percentile()
- `poker/strategy.py` — decide(msg) -> dict
- `poker/client.py` — PokerClient class with WebSocket connect/reconnect

## Acceptance criteria
- `pytest tests/test_evaluator.py -v` passes
- `pytest tests/test_strategy.py -v` passes
- `pytest tests/test_client.py -v` passes
- No global state in any module
