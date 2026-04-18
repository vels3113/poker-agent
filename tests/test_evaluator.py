from poker.evaluator import hand_rank, preflop_strength

def test_preflop_strength_aces():
    assert preflop_strength(["Ah", "As"]) > 0.9

def test_preflop_strength_72o():
    assert preflop_strength(["7h", "2c"]) < 0.2

def test_hand_rank_with_board():
    # royal flush beats garbage; treys: lower score = better hand
    score = hand_rank(["Ah", "Kh"], ["Qh", "Jh", "Th", "2c", "3d"])
    assert score < hand_rank(["7h", "2c"], ["Qh", "Jh", "Th", "2c", "3d"])

def test_hand_rank_partial_board():
    # works with 3-card flop too
    score = hand_rank(["Ah", "As"], ["Kh", "Qd", "2c"])
    assert score is not None
