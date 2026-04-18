#!/usr/bin/env python3
"""
Evaluate poker/strategy.py against the PokerBench test split.

Usage:
  python scripts/eval_pokerbench.py [--limit N]

Results are appended to docs/eval-results.jsonl and a summary is printed.
If a previous entry exists, accuracy deltas are shown.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from datasets import load_dataset  # noqa: E402
from poker.strategy import decide  # noqa: E402

RESULTS_FILE = ROOT / "docs" / "eval-results.jsonl"

RANK_MAP = {
    "ace": "A", "king": "K", "queen": "Q", "jack": "J", "ten": "T",
    "nine": "9", "eight": "8", "seven": "7", "six": "6", "five": "5",
    "four": "4", "three": "3", "two": "2",
}
SUIT_MAP = {
    "heart": "h", "hearts": "h", "club": "c", "clubs": "c",
    "diamond": "d", "diamonds": "d", "spade": "s", "spades": "s",
}


def parse_card(text: str) -> str | None:
    t = text.strip().lower()
    for rank, rsym in RANK_MAP.items():
        if t.startswith(rank):
            for suit, ssym in SUIT_MAP.items():
                if suit in t:
                    return rsym + ssym
    return None


def parse_holding(instr: str) -> list[str] | None:
    m = re.search(r"your holding is \[(.+?)\]", instr, re.IGNORECASE)
    if not m:
        return None
    parts = re.split(r"\s+and\s+", m.group(1), flags=re.IGNORECASE)
    cards = [parse_card(p) for p in parts]
    return cards if all(cards) else None


def parse_board_cards(text: str) -> list[str]:
    cards = []
    for m in re.finditer(
        r"(Ace|King|Queen|Jack|Ten|Nine|Eight|Seven|Six|Five|Four|Three|Two)"
        r"\s+[Oo]f\s+(Heart|Club|Diamond|Spade)s?",
        text,
    ):
        c = parse_card(m.group(1) + " of " + m.group(2))
        if c:
            cards.append(c)
    return cards


def parse_instruction(instr: str, turn_id: int = 0) -> dict:
    has_river = bool(re.search(r"[Tt]he river comes", instr))
    has_turn  = bool(re.search(r"[Tt]he turn comes",  instr))
    has_flop  = bool(re.search(r"[Tt]he flop comes",  instr))
    if has_river:
        street = "river"
    elif has_turn:
        street = "turn"
    elif has_flop:
        street = "flop"
    else:
        street = "preflop"

    community: list[str] = []
    for pattern, stop in [
        (r"[Tt]he flop comes (.+?)(?:,\s*then|\.\s)", "flop"),
        (r"[Tt]he turn comes (.+?)(?:,\s*then|\.\s)", "turn"),
        (r"[Tt]he river comes (.+?)(?:,\s*then|\.\s)", "river"),
    ]:
        m = re.search(pattern, instr)
        if m:
            community += parse_board_cards(m.group(1))
        if stop == street:
            break

    m = re.search(r"current pot size is ([\d.]+)", instr, re.IGNORECASE)
    pot = float(m.group(1)) if m else 10.0

    hole = parse_holding(instr) or ["Ah", "Kh"]

    sections = re.split(r"[Tt]he (?:flop|turn|river) comes", instr)
    current = sections[-1] if len(sections) > 1 else instr
    last_actions = re.findall(r"\b(check|bet|raise|call|fold)\b", current, re.IGNORECASE)
    last = last_actions[-1].lower() if last_actions else "check"

    if last == "check" or not last_actions:
        to_call, available = 0, ["check", "bet", "raise"]
    else:
        to_call, available = 1, ["call", "fold", "raise"]

    return {
        "turn_id": turn_id,
        "street": street,
        "hole_cards": hole,
        "community": community,
        "pot": int(pot),
        "to_call": to_call,
        "stack": 100,
        "min_raise": max(2, to_call * 2),
        "valid_actions": available,
    }


def action_class(label: str) -> str:
    return str(label).split()[0].lower()


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()[:7]
    except Exception:
        return "unknown"


def load_last_result() -> dict | None:
    if not RESULTS_FILE.exists():
        return None
    lines = RESULTS_FILE.read_text().strip().splitlines()
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return None


def fmt_delta(current: float, previous: float | None) -> str:
    if previous is None:
        return ""
    delta = current - previous
    sign = "+" if delta >= 0 else ""
    return f"  ({sign}{delta:+.2%} vs prev)"


def print_summary(result: dict, prev: dict | None) -> None:
    n, correct = result["n"], result["correct"]
    acc = result["accuracy"]
    prev_acc = prev["accuracy"] if prev else None

    print(f"\n{'='*55}")
    print(f"  PokerBench evaluation — commit {result['commit']}")
    print(f"  {datetime.fromisoformat(result['timestamp']).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*55}")
    print(f"  Overall accuracy: {acc:.2%}  ({correct}/{n}){fmt_delta(acc, prev_acc)}")
    if prev:
        print(f"  (compared to commit {prev['commit']})")
    print()
    print("  By street:")
    prev_by_street = prev.get("by_street", {}) if prev else {}
    for street in ("preflop", "flop", "turn", "river"):
        if street not in result["by_street"]:
            continue
        c, t = result["by_street"][street]
        s_acc = c / t
        p_acc = None
        if street in prev_by_street:
            pc, pt = prev_by_street[street]
            p_acc = pc / pt
        print(f"    {street:8s}  {s_acc:.2%}  ({c}/{t}){fmt_delta(s_acc, p_acc)}")
    print()
    print("  Confusion matrix (gold → predicted):")
    conf = result["confusion"]
    all_cls = sorted(set(k for d in conf.values() for k in d) | set(conf.keys()))
    header = f"    {'gold\\pred':10s}" + "".join(f"{c:>8s}" for c in all_cls)
    print(header)
    for g in all_cls:
        row = f"    {g:10s}" + "".join(f"{conf.get(g, {}).get(p, 0):>8d}" for p in all_cls)
        print(row)
    print(f"{'='*55}\n")


def run_eval(limit: int) -> dict:
    print(f"Streaming PokerBench test split (limit={limit})...", flush=True)
    ds = load_dataset("RZ412/PokerBench", split="test", streaming=True)

    correct = total = errors = 0
    by_street: dict[str, list[int]] = {}
    confusion: dict[str, dict[str, int]] = {}

    for i, row in enumerate(ds):
        if i >= limit:
            break
        try:
            msg = parse_instruction(row["instruction"], turn_id=i)
            result = decide(msg)
            pred = action_class(result["action"])
            gold = action_class(row["output"])
            street = msg["street"]

            by_street.setdefault(street, [0, 0])
            confusion.setdefault(gold, {})
            confusion[gold][pred] = confusion[gold].get(pred, 0) + 1

            hit = int(pred == gold)
            correct += hit
            total += 1
            by_street[street][0] += hit
            by_street[street][1] += 1
        except Exception:
            errors += 1

        if (i + 1) % 2000 == 0:
            print(f"  {i+1}/{limit}  running accuracy: {correct/(total or 1):.2%}", flush=True)

    return {
        "commit": git_commit(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "n": total,
        "correct": correct,
        "errors": errors,
        "accuracy": correct / total if total else 0.0,
        "by_street": {k: v for k, v in by_street.items()},
        "confusion": confusion,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate strategy.py on PokerBench")
    parser.add_argument("--limit", type=int, default=11000,
                        help="Number of test rows to evaluate (default: 11000)")
    args = parser.parse_args()

    prev = load_last_result()
    result = run_eval(args.limit)

    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_FILE.open("a") as f:
        f.write(json.dumps(result) + "\n")

    print_summary(result, prev)


if __name__ == "__main__":
    main()
