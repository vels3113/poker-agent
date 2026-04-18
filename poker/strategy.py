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
