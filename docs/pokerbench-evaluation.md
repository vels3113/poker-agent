# Evaluating the Bot on PokerBench

[PokerBench](https://huggingface.co/datasets/RZ412/PokerBench) (arXiv:2501.08328) is a 574k-row dataset of 6-handed No-Limit Texas Hold'em game states paired with solver-optimal decisions. It covers preflop (61k rows) and postflop (513k rows) situations across flop, turn, and river streets.

## Dataset Fields (CSV format)

**Preflop CSV columns:**

| Column | Example | Notes |
|---|---|---|
| `prev_line` | `UTG/2.0bb/BTN/call/SB/13.0bb` | `/`-delimited action history |
| `hero_pos` | `SB` | UTG HJ CO BTN SB BB |
| `hero_holding` | `KdKc` | Two-card treys notation |
| `correct_decision` | `call` | Solver action |
| `available_moves` | `['call', 'fold']` | Legal actions |
| `pot_size` | `117.0` | In chips |

**Postflop CSV adds:**

| Column | Example |
|---|---|
| `board_flop` | `Ks7h2d` |
| `board_turn` | `Th` |
| `board_river` | `2c` |
| `evaluation_at` | `Flop` / `Turn` / `River` |
| `postflop_action` | `OOP_CHECK/IP_BET_5` |
| `holding` | `AdKh` |

## Mapping PokerBench → `decide()` message dict

`decide()` expects:

```python
{
    "turn_id": int,        # dummy value for offline eval
    "street":  str,        # "preflop" | "flop" | "turn" | "river"
    "hole_cards": list,    # ["Kd", "Kc"]
    "community":  list,    # [] on preflop; up to 5 cards
    "pot":      int,
    "to_call":  int,       # chips needed to continue
    "stack":    int,
    "min_raise": int,
    "valid_actions": list, # e.g. ["call", "fold", "raise 20"]
}
```

Key derivations from PokerBench fields:

- **`street`** — use `evaluation_at` (lowercase) for postflop; `"preflop"` for preflop rows.
- **`hole_cards`** — split `holding` / `hero_holding` into a two-element list: `["Kd", "Kc"]`.
- **`community`** — concatenate board cards present for the street. Empty list for preflop.
- **`to_call`** — parse from `prev_line` / `postflop_action`: find the last raise/bet not yet matched by the hero. Zero if the last action is a check or hero has already matched.
- **`pot`** — use `pot_size`.
- **`stack`** — PokerBench starts everyone at 100bb; subtract chips committed. Use 100 × big_blind as a default when exact stack is not tracked.
- **`min_raise`** — conventionally 2 × the last bet size; default to `max(2, to_call * 2)` when not explicitly available.
- **`valid_actions`** — reconstruct from `available_moves`, converting raise entries to `"raise <min_raise>"`.

## Normalising bot output for comparison

`decide()` returns an action dict. Map it back to a PokerBench label:

```python
def normalise(action_dict: dict) -> str:
    a = action_dict["action"]
    if a in ("fold", "check", "call"):
        return a
    # raise/bet — PokerBench labels include amounts: "bet 18", "raise 13"
    return f"{a} {action_dict['amount']}"
```

For a coarse accuracy metric, ignore the amount and compare only the action class:

```python
def action_class(label: str) -> str:
    return label.split()[0]  # "bet 18" → "bet"
```

## Running the evaluation

Install dependencies and load the dataset:

```bash
uv pip install datasets pandas
```

```python
import ast, pandas as pd
from datasets import load_dataset
from poker.strategy import decide

# --- load ---
ds = load_dataset("RZ412/PokerBench", split="test")  # 11k postflop test rows
df = ds.to_pandas()

# --- build msg dicts ---
BIG_BLIND = 1
START_STACK = 100 * BIG_BLIND

def row_to_msg(row: pd.Series, turn_id: int = 0) -> dict:
    street = row.get("evaluation_at", "preflop").lower()
    holding = row.get("holding") or row.get("hero_holding", "")
    hole = [holding[:2], holding[2:]]

    community = []
    for field in ("board_flop", "board_turn", "board_river"):
        val = row.get(field, "")
        if pd.notna(val) and val:
            community += [val[i:i+2] for i in range(0, len(str(val)), 2)]
        if field == "board_flop" and street == "flop":
            break
        if field == "board_turn" and street == "turn":
            break

    pot = float(row.get("pot_size", 10))
    available = ast.literal_eval(row.get("available_moves", "['call','fold']"))
    to_call = 0 if "check" in available else BIG_BLIND  # simplified; refine if needed
    min_raise = max(BIG_BLIND * 2, to_call * 2)

    return {
        "turn_id": turn_id,
        "street": street,
        "hole_cards": hole,
        "community": community,
        "pot": int(pot),
        "to_call": int(to_call),
        "stack": START_STACK,
        "min_raise": min_raise,
        "valid_actions": available,
    }

# --- evaluate ---
correct_class = correct_total = 0
for i, row in df.iterrows():
    msg = row_to_msg(row, turn_id=i)
    result = decide(msg)
    pred = action_class(result["action"])
    gold = action_class(str(row["correct_decision"]))
    if pred == gold:
        correct_class += 1
    correct_total += 1

print(f"Action-class accuracy: {correct_class / correct_total:.2%}  ({correct_class}/{correct_total})")
```

## Expected results and limitations

The bot is a **rule-based heuristic** (pot-odds threshold + hand-strength percentile). It will not match solver decisions for bet-sizing, mixed strategies, or position-dependent ranges. Expected action-class accuracy is roughly in the 40–55% range on postflop rows and somewhat higher on preflop rows where the action space is narrower.

Useful breakdowns to add:

- Accuracy by `street` (preflop / flop / turn / river)
- Accuracy by `hero_pos` (position-dependent leaks)
- Confusion matrix over fold / check / call / bet-raise classes
- Separately track rows where `to_call == 0` (check/bet decisions) vs. `to_call > 0` (call/fold/raise)

## Next steps

- **LLM layer** (`--llm` flag in the roadmap): replace or augment `decide()` with a Claude API call prompted with the natural-language `instruction` field from PokerBench JSON, then measure accuracy improvement.
- **Fine-tuning baseline**: the PokerBench paper fine-tunes LLaMA 3-8B on the 500k postflop train split; that accuracy can serve as an upper-bound reference.
