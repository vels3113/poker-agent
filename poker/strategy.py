from poker.evaluator import hand_rank_percentile
from poker.ranges import preflop_threshold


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
    pot_odds = to_call / (pot + to_call) if (pot + to_call) > 0 else 0.0

    permitted = {a.split()[0] for a in msg.get("valid_actions", [])}

    def action(a: str, amount: int = 0) -> dict:
        return {"type": "action", "turn_id": turn_id, "action": a, "amount": amount}

    # Free check
    if to_call == 0:
        # Bet strong hands (value bet ~33% pot)
        if strength > 0.75 and min_raise <= stack:
            if "raise" not in permitted:
                return action("check", 0)
            bet = max(min_raise, int(pot * 0.33))
            bet = min(bet, stack)
            return action("raise", bet)
        return action("check", 0)

    # Facing a bet
    if street == "preflop":
        threshold = preflop_threshold(msg.get("position", ""))
        if strength > threshold + pot_odds:
            return action("call", min(to_call, stack))
        else:
            return action("fold", 0)
    if strength > pot_odds + 0.15:
        # Strong hand: reraise if very strong, else call
        if strength > 0.75 and min_raise <= stack and street in ("preflop", "flop"):
            if "raise" not in permitted:
                return action("call", min(to_call, stack))
            raise_to = min(min_raise * 2, stack)
            return action("raise", raise_to)
        return action("call", min(to_call, stack))

    if strength > pot_odds:
        return action("call", min(to_call, stack))

    return action("fold", 0)
