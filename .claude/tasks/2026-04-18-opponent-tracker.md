---
status: pending
parallel: true
depends_on: []
---

## Goal
Build a per-opponent stat tracker that accumulates VPIP and aggression from `round_end` and `event` messages, so `decide()` can adjust to opponent tendencies.

## Scope
- Create: `poker/tracker.py` — exports `OpponentTracker` class with `update(msg: dict)` and `get_stats(username: str) -> dict`
- Modify: `poker/client.py` — instantiate one `OpponentTracker` on `PokerClient.__init__`; call `tracker.update(msg)` in `_handle()` for `round_end` and `event` messages
- Create: `tests/test_tracker.py` — unit tests for stat accumulation

## Acceptance criteria
- `tracker.update(round_end_msg)` increments the correct player's hand count
- `tracker.get_stats(username)["vpip"]` is a float between 0.0 and 1.0
- `tracker.get_stats("unknown")` returns default zeroed stats without raising
- `pytest tests/test_tracker.py -v` passes
- `pytest tests/test_client.py -v` still passes (no regression)
- `OpponentTracker` holds no global state; all data lives on the instance
