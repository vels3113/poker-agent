# poker-agent

A rule-based WebSocket poker bot that connects to a tournament dealer server, evaluates hand strength, and makes decisions based on pot odds and hand-ranking heuristics.

> Built at **[Bot Battle: Hackathon Day – Build Your Player 🎲](https://lu.ma/build-a-bot)** — hosted by [The AI Collective](https://lu.ma/build-a-bot) in Yerevan, Armenia on April 18, 2026. Participants competed live by building bots that reason under pressure, weigh probabilities, and act on incomplete information.

## Architecture

```
bot.py                         CLI entry point (argparse)
└─ poker/client.py             WebSocket connection, registration, auto-reconnect
   ├─ poker/tracker.py         OpponentTracker — accumulates VPIP & aggression per player
   └─ poker/strategy.py        decide() — multi-factor rule engine
      ├─ poker/evaluator.py    Hand strength & equity (wraps treys)
      ├─ poker/ranges.py       Position-aware preflop thresholds
      └─ poker/strategy_config.py  Tunable constants (thresholds, bonuses, adjustments)
```

**Design rule:** no global state. All state passes through function arguments or instance attributes on `PokerClient`.

## Setup

```bash
uv venv venv
source venv/bin/activate
uv pip install -r requirements.txt -r requirements-dev.txt
```

## Running Locally

To test against a local dealer server (no live tournament needed), see [docs/running-locally.md](docs/running-locally.md). The dealer from `poker-moker-main/` runs in WebSocket-only mode without Telegram, and the repo includes dummy bots to fill seats.

## Running the Bot

```bash
python bot.py --team YourTeamName --invite POKER-XXXX --url ws://host:9000
```

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--team` | yes | — | Your team/bot name |
| `--invite` | yes | — | Invite code (format: `POKER-XXXX`) |
| `--url` | no | `ws://localhost:9000` | Dealer WebSocket address |

## Testing

```bash
pytest -v                                      # all tests
pytest tests/test_evaluator.py -v             # evaluator only
pytest tests/test_strategy.py::test_fold_terrible_hand_big_bet -v
```

All 12 tests pass (evaluator: 4, strategy: 5, client: 3).

## Module Reference

### `poker/evaluator.py`

| Function | Input | Output | Notes |
|----------|-------|--------|-------|
| `preflop_strength(hole_cards)` | `["Ah", "Kd"]` | `float` 0–1 | Rank table + 0.04 suited bonus |
| `hand_rank(hole_cards, community)` | card lists | `int` | Lower = better (treys scale) |
| `hand_rank_percentile(hole_cards, community)` | card lists | `float` 0–1 | 1.0 = nuts; works with 3–5 community cards |

### `poker/strategy.py`

`decide(msg: dict) -> dict` — pure function, no side effects.

Base logic:
- `strength = hand_rank_percentile(hole, community)` (falls back to `preflop_strength` pre-flop)
- `pot_odds = to_call / (pot + to_call)`
- **Check** when `to_call == 0`; value-bet if `strength > value_bet_strength` threshold
- **Fold** when `strength < pot_odds`; **call** otherwise; **raise** on strong hands

Adjustments applied on top of pot odds:

| Factor | Effect |
|--------|--------|
| Position (CO/BTN vs. SB/BB) | ±threshold via `poker/ranges.py` |
| Opponent VPIP & aggression | Loosen vs. nits, tighten vs. maniacs |
| Board texture (monotone / paired / connected) | Raise threshold on dangerous boards |
| Draw potential (flush/straight draw) | Draw bonus when board is dry |
| Stack depth (<15bb short / >50bb deep) | Tighter short-stacked, looser deep |
| Multiway pot (3-way / 4+) | Increasing tightness with more players |
| River blockers | Small bonus when hole cards block top-board ranks |
| Reverse implied odds | Extra fold equity on weak draws vs. dangerous boards |
| Hero image (own VPIP / aggression) | Tighten when perceived as loose/aggressive |

### `poker/client.py`

`PokerClient(team, invite, url)` — manages the WebSocket lifecycle.

- `run()` — connect, register, event loop with exponential-backoff reconnect (1s → 30s)
- `_register()` — sends `register` message; includes `token` on reconnect
- `_handle(msg)` — dispatches by message type; on `turn` enriches the message with `opponent_stats` and `hero_stats` from `OpponentTracker` before calling `decide()`; feeds `event` and `round_end` messages back into the tracker

### `poker/tracker.py`

`OpponentTracker` — stateful per-player stats accumulator (instance held on `PokerClient`).

Tracks VPIP and aggression frequency for each opponent from `event` and `round_end` messages. Stats are injected into every `turn` message so `decide()` can adapt its thresholds without holding any global state.

## WebSocket Protocol

Full reference: [ws-bot-guide (1).md](ws-bot-guide%20(1).md)

**Bot must reply to every `turn` message within 5 seconds:**

```json
// Incoming turn
{
  "type": "turn", "turn_id": 42, "round": 5, "street": "flop",
  "pot": 360, "stack": 970, "to_call": 120, "min_raise": 240,
  "hole_cards": ["Ah", "Kd"], "community": ["9s", "Js", "7d"],
  "valid_actions": ["fold", "call 120", "raise 240-970"]
}

// Reply
{
  "type": "action", "turn_id": 42,
  "action": "fold|check|call|raise",
  "amount": 0
}
```

**Card format:** `treys` notation — rank + suit lowercase. Examples: `"Ah"` (ace of hearts), `"Td"` (ten of diamonds). Suits: `h c d s`.

**Reconnection:** the `registered` response contains a `token`; include it in the next `register` message to resume your session after a disconnect.

## Planned Enhancements

In priority order (see [docs/plans/2026-04-18-poker-bot-rule-based.md](docs/plans/2026-04-18-poker-bot-rule-based.md)):

1. **LLM decision layer** — `--llm` flag wrapping `decide()` with a Claude API call for reasoning
2. **Opponent tracking** — `poker/tracker.py` accumulating per-player VPIP and aggression stats from `round_end` and `event` messages
3. **Position-aware preflop ranges** — `poker/ranges.py` (UTG tight, BTN loose)
4. **Pot odds refinement** — track total invested chips per street for accurate equity math
