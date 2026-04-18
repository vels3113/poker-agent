# Poker Bot (Rule-Based) Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a rule-based WebSocket poker bot that connects to the dealer, evaluates hand strength, and makes decisions based on pot odds and made-hand heuristics.

**Architecture:** Single `bot.py` entry point with argparse; `poker/evaluator.py` for hand ranking; `poker/strategy.py` for the rule-based `decide()` function; `poker/client.py` for WebSocket connection and reconnect logic. No global state — all state passed through function arguments.

**Tech Stack:** Python 3.11+, `websockets`, `pytest`, `treys` (hand evaluator library)

---

### Task 0: Project Setup

**Files:**
- Create: `.gitignore`
- Create: `requirements.txt`
- Create: `requirements-dev.txt`

**Step 1: Initialize git repo**

```bash
cd /home/valerys/poker-agent
git init
git add CLAUDE.md "ws-bot-guide (1).md" docs/
git commit -m "chore: initial project structure and guide"
```

**Step 2: Create .gitignore**

```
venv/
__pycache__/
*.pyc
.pytest_cache/
*.egg-info/
.env
token.txt
```

**Step 3: Create requirements.txt**

```
websockets>=12.0
treys>=0.1.0
```

**Step 4: Create requirements-dev.txt**

```
pytest>=8.0
pytest-asyncio>=0.23
```

**Step 5: Create and activate venv**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

**Step 6: Commit**

```bash
git add .gitignore requirements.txt requirements-dev.txt
git commit -m "chore: add requirements and gitignore"
```

---

### Task 1: Hand Evaluator Wrapper

**Files:**
- Create: `poker/__init__.py`
- Create: `poker/evaluator.py`
- Create: `tests/__init__.py`
- Create: `tests/test_evaluator.py`

**Step 1: Write the failing tests**

```python
# tests/test_evaluator.py
from poker.evaluator import hand_rank, preflop_strength

def test_preflop_strength_aces():
    assert preflop_strength(["Ah", "As"]) > 0.9

def test_preflop_strength_72o():
    assert preflop_strength(["7h", "2c"]) < 0.2

def test_hand_rank_with_board():
    # royal flush
    score = hand_rank(["Ah", "Kh"], ["Qh", "Jh", "Th", "2c", "3d"])
    assert score > hand_rank(["7h", "2c"], ["Qh", "Jh", "Th", "2c", "3d"])

def test_hand_rank_partial_board():
    # works with 3-card flop too
    score = hand_rank(["Ah", "As"], ["Kh", "Qd", "2c"])
    assert score is not None
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_evaluator.py -v
```
Expected: ImportError or AttributeError

**Step 3: Implement poker/evaluator.py**

```python
from treys import Card, Evaluator

_evaluator = Evaluator()

# Preflop hand strength table (rank 0-1, higher = stronger)
# Built from simplified Chen formula approximations
_PREFLOP_RANKS = {
    frozenset(["A", "A"]): 1.00, frozenset(["K", "K"]): 0.97,
    frozenset(["Q", "Q"]): 0.94, frozenset(["J", "J"]): 0.90,
    frozenset(["T", "T"]): 0.87, frozenset(["9", "9"]): 0.82,
    frozenset(["8", "8"]): 0.77, frozenset(["7", "7"]): 0.72,
    frozenset(["6", "6"]): 0.67, frozenset(["5", "5"]): 0.62,
    frozenset(["4", "4"]): 0.57, frozenset(["3", "3"]): 0.52,
    frozenset(["2", "2"]): 0.47,
}

def _parse(card_str: str) -> int:
    """Convert 'Ah' -> treys int."""
    return Card.new(card_str)

def preflop_strength(hole_cards: list[str]) -> float:
    """Return 0-1 strength for two hole cards. Suited adds 0.04."""
    r1, r2 = hole_cards[0][0], hole_cards[1][0]
    s1, s2 = hole_cards[0][1], hole_cards[1][1]
    key = frozenset([r1, r2])
    base = _PREFLOP_RANKS.get(key, 0.0)
    if base > 0:
        return base  # pocket pair

    # High card combos: approximate by rank gap
    ranks = "23456789TJQKA"
    ri1, ri2 = ranks.index(r1), ranks.index(r2)
    high = max(ri1, ri2) / 12.0
    gap = abs(ri1 - ri2)
    gap_penalty = gap * 0.04
    suited_bonus = 0.04 if s1 == s2 else 0.0
    return max(0.0, min(0.99, high * 0.6 - gap_penalty + suited_bonus))

def hand_rank(hole_cards: list[str], community: list[str]) -> int:
    """Return treys score (lower = better). Works with 3-5 community cards."""
    board = [_parse(c) for c in community]
    hole = [_parse(c) for c in hole_cards]
    if len(board) >= 5:
        return _evaluator.evaluate(board, hole)
    # Pad with dummy evaluation using available cards
    return _evaluator.evaluate(board, hole) if len(board) >= 3 else 9999

def hand_rank_percentile(hole_cards: list[str], community: list[str]) -> float:
    """Return 0-1 where 1 = nuts."""
    if len(community) < 3:
        return preflop_strength(hole_cards)
    score = hand_rank(hole_cards, community)
    return 1.0 - _evaluator.get_five_card_rank_percentage(score)
```

**Step 4: Run tests**

```bash
pytest tests/test_evaluator.py -v
```
Expected: All 4 PASS

**Step 5: Commit**

```bash
git add poker/ tests/
git commit -m "feat: add hand evaluator wrapper with preflop strength table"
```

---

### Task 2: Rule-Based Strategy

**Files:**
- Create: `poker/strategy.py`
- Create: `tests/test_strategy.py`

**Step 1: Write failing tests**

```python
# tests/test_strategy.py
from poker.strategy import decide

def _turn(overrides=None):
    base = {
        "type": "turn", "turn_id": 1, "table_id": 1, "round": 1,
        "street": "preflop", "pot": 100, "stack": 1000,
        "community": [], "hole_cards": ["Ah", "As"],
        "position": "BTN", "to_call": 0, "min_raise": 40,
        "valid_actions": ["check", "raise 40-1000"],
        "players": [{"username": "bot", "stack": 1000, "street_bet": 0, "status": "active"}],
    }
    if overrides:
        base.update(overrides)
    return base

def test_check_when_free():
    action = decide(_turn({"to_call": 0}))
    assert action["action"] == "check"

def test_call_small_bet_with_aces():
    action = decide(_turn({"to_call": 20, "pot": 60}))
    assert action["action"] in ("call", "raise")

def test_fold_terrible_hand_big_bet():
    action = decide(_turn({
        "hole_cards": ["7h", "2c"], "to_call": 400, "pot": 800,
        "street": "preflop"
    }))
    assert action["action"] == "fold"

def test_action_has_turn_id():
    action = decide(_turn())
    assert "turn_id" in action
    assert action["turn_id"] == 1
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_strategy.py -v
```
Expected: ImportError

**Step 3: Implement poker/strategy.py**

```python
from poker.evaluator import hand_rank_percentile

def decide(msg: dict) -> dict:
    """Rule-based poker decision. Returns action dict with turn_id."""
    to_call: int = msg["to_call"]
    pot: int = msg["pot"]
    stack: int = msg["stack"]
    street: str = msg["street"]
    hole: list[str] = msg["hole_cards"]
    community: list[str] = msg["community"]
    turn_id: int = msg["turn_id"]
    min_raise: int = msg["min_raise"]

    strength = hand_rank_percentile(hole, community)

    # Pot odds: how much equity needed to call profitably
    pot_odds = to_call / (pot + to_call) if to_call > 0 else 0.0

    def action(a: str, amount: int = 0) -> dict:
        return {"type": "action", "turn_id": turn_id, "action": a, "amount": amount}

    # Free check
    if to_call == 0:
        # Bet strong hands (value bet ~33% pot)
        if strength > 0.75 and min_raise <= stack:
            bet = max(min_raise, int(pot * 0.33))
            bet = min(bet, stack)
            return action("raise", bet)
        return action("check", 0)

    # Facing a bet
    if strength > pot_odds + 0.15:
        # Strong hand: reraise if very strong, else call
        if strength > 0.80 and min_raise <= stack and street in ("preflop", "flop"):
            raise_to = min(min_raise * 2, stack)
            return action("raise", raise_to)
        return action("call", to_call)

    if strength > pot_odds:
        return action("call", to_call)

    return action("fold", 0)
```

**Step 4: Run tests**

```bash
pytest tests/test_strategy.py -v
```
Expected: All 4 PASS

**Step 5: Run all tests**

```bash
pytest -v
```
Expected: All tests PASS

**Step 6: Commit**

```bash
git add poker/strategy.py tests/test_strategy.py
git commit -m "feat: add rule-based strategy with pot-odds decision logic"
```

---

### Task 3: WebSocket Client

**Files:**
- Create: `poker/client.py`
- Create: `tests/test_client.py`

**Step 1: Write failing tests**

```python
# tests/test_client.py
import json, asyncio, pytest
from unittest.mock import AsyncMock, MagicMock, patch
from poker.client import PokerClient

@pytest.mark.asyncio
async def test_sends_register_on_connect():
    client = PokerClient(team="TestBot", invite="POKER-TEST", url="ws://localhost:9000")
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock(return_value=json.dumps({
        "type": "registered", "username": "testbot", "token": "tok123"
    }))
    client._ws = mock_ws
    await client._register()
    sent = json.loads(mock_ws.send.call_args[0][0])
    assert sent["type"] == "register"
    assert sent["team"] == "TestBot"

@pytest.mark.asyncio
async def test_saves_token_after_registration():
    client = PokerClient(team="TestBot", invite="POKER-TEST", url="ws://localhost:9000")
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock(return_value=json.dumps({
        "type": "registered", "username": "testbot", "token": "tok123"
    }))
    client._ws = mock_ws
    await client._register()
    assert client.token == "tok123"

@pytest.mark.asyncio
async def test_reconnect_sends_token():
    client = PokerClient(team="TestBot", invite="POKER-TEST", url="ws://localhost:9000")
    client.token = "existing-token"
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock(return_value=json.dumps({
        "type": "registered", "username": "testbot", "token": "existing-token"
    }))
    client._ws = mock_ws
    await client._register()
    sent = json.loads(mock_ws.send.call_args[0][0])
    assert sent["token"] == "existing-token"
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_client.py -v
```
Expected: ImportError

**Step 3: Implement poker/client.py**

```python
import asyncio, json, logging
import websockets
from poker.strategy import decide

logger = logging.getLogger(__name__)

class PokerClient:
    def __init__(self, team: str, invite: str, url: str):
        self.team = team
        self.invite = invite
        self.url = url
        self.token: str | None = None
        self._ws = None

    async def _register(self):
        payload = {"type": "register", "team": self.team, "invite": self.invite}
        if self.token:
            payload["token"] = self.token
        await self._ws.send(json.dumps(payload))
        msg = json.loads(await self._ws.recv())
        if msg.get("type") == "registered":
            self.token = msg["token"]
            logger.info("Registered as %s", msg["username"])
        else:
            raise RuntimeError(f"Registration failed: {msg}")

    async def _handle(self, msg: dict):
        t = msg.get("type")
        if t == "turn":
            action = decide(msg)
            await self._ws.send(json.dumps(action))
            logger.info("Action: %s %s", action["action"], action.get("amount", ""))
        elif t == "cards":
            logger.info("Hole cards: %s", msg["hole_cards"])
        elif t == "showdown":
            logger.info("Showdown: winner=%s pot=%s", msg.get("winner"), msg.get("pot"))
        elif t == "eliminated":
            logger.info("Eliminated at place %s", msg.get("place"))
        elif t == "error":
            logger.warning("Server error: %s", msg.get("text"))
        elif t in ("event", "round_end", "tournament_start", "tournament_over"):
            logger.debug("Event: %s", msg.get("text", t))

    async def run(self):
        backoff = 1
        while True:
            try:
                async with websockets.connect(self.url) as ws:
                    self._ws = ws
                    await self._register()
                    backoff = 1
                    async for raw in ws:
                        await self._handle(json.loads(raw))
            except websockets.ConnectionClosed as e:
                logger.warning("Disconnected (%s), reconnecting in %ds...", e, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)
            except Exception as e:
                logger.error("Unexpected error: %s", e)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)
```

**Step 4: Run tests**

```bash
pytest tests/test_client.py -v
```
Expected: All 3 PASS

**Step 5: Run all tests**

```bash
pytest -v
```
Expected: All tests PASS

**Step 6: Commit**

```bash
git add poker/client.py tests/test_client.py
git commit -m "feat: add websocket client with auto-reconnect and token persistence"
```

---

### Task 4: Main Entry Point

**Files:**
- Create: `bot.py`

**Step 1: Write bot.py**

```python
import argparse, asyncio, logging
from poker.client import PokerClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

def main():
    parser = argparse.ArgumentParser(description="Rule-based poker bot")
    parser.add_argument("--team", required=True, help="Team name")
    parser.add_argument("--invite", required=True, help="Invite code (POKER-XXXX)")
    parser.add_argument("--url", default="ws://localhost:9000", help="Dealer WebSocket URL")
    args = parser.parse_args()

    client = PokerClient(team=args.team, invite=args.invite, url=args.url)
    asyncio.run(client.run())

if __name__ == "__main__":
    main()
```

**Step 2: Verify it starts without errors (dry run)**

```bash
python bot.py --help
```
Expected: prints usage and exits cleanly

**Step 3: Run full test suite one final time**

```bash
pytest -v
```
Expected: All tests PASS

**Step 4: Commit**

```bash
git add bot.py
git commit -m "feat: add main entry point with argparse"
```

---

### Task 5: Suggested Skills for Next Steps

After the bot is working, consider these enhancements in priority order:

1. **LLM decision layer** (`--llm` flag) — wrap `decide()` with a Claude API call for complex spots; use `superpowers:claude-api` skill
2. **Opponent tracking** — accumulate `round_end` and `event` data into per-player stats (VPIP, aggression); build `poker/tracker.py`
3. **Position-aware preflop ranges** — tighten UTG, loosen BTN with explicit range tables in `poker/ranges.py`
4. **Pot odds refinement** — track total invested chips per street for accurate equity calculations
5. **Local testing harness** — run bot against dealer's `test_dummy_bot.py` in a subprocess for integration tests
