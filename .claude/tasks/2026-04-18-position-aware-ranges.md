---
status: pending
parallel: true
depends_on: []
---

## Goal
Add a position-aware preflop range table so `decide()` tightens or loosens its opening threshold based on table position.

## Scope
- Create: `poker/ranges.py` — exports `preflop_threshold(position: str) -> float`
- Modify: `poker/strategy.py` — replace the hardcoded `strength > pot_odds + 0.15` preflop guard with `strength > preflop_threshold(position) + pot_odds`
- Create: `tests/test_ranges.py` — unit tests for the threshold table

## Acceptance criteria
- `preflop_threshold("UTG")` returns a value >= `preflop_threshold("BTN")` (tighter early position)
- `preflop_threshold("BTN")` returns a value >= `preflop_threshold("BB")` (BB gets discount)
- `pytest tests/test_ranges.py -v` passes
- `pytest tests/test_strategy.py -v` still passes (no regression)
- No global mutable state; the range table is a module-level constant dict
