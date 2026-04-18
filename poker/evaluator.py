from treys import Card, Evaluator

_evaluator = Evaluator()

# Preflop hand strength table (rank 0-1, higher = stronger)
_PREFLOP_RANKS = {
    "A": 1.00, "K": 0.97, "Q": 0.94, "J": 0.90, "T": 0.87,
    "9": 0.82, "8": 0.77, "7": 0.72, "6": 0.67, "5": 0.62,
    "4": 0.57, "3": 0.52, "2": 0.47,
}


def _parse(card_str: str) -> int:
    """Convert 'Ah' -> treys int."""
    return Card.new(card_str)


def preflop_strength(hole_cards: list[str]) -> float:
    """Return 0-1 strength for two hole cards. Suited adds 0.04."""
    r1, r2 = hole_cards[0][0], hole_cards[1][0]
    s1, s2 = hole_cards[0][1], hole_cards[1][1]
    if r1 == r2:
        return _PREFLOP_RANKS.get(r1, 0.47)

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
    if len(board) >= 3:
        return _evaluator.evaluate(board, hole)
    return 9999


def hand_rank_percentile(hole_cards: list[str], community: list[str]) -> float:
    """Return 0-1 where 1 = nuts."""
    if len(community) < 3:
        return preflop_strength(hole_cards)
    score = hand_rank(hole_cards, community)
    return 1.0 - _evaluator.get_five_card_rank_percentage(score)
