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
    action = decide(_turn({"to_call": 0, "hole_cards": ["7h", "2c"]}))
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

def test_value_bet_when_free_with_strong_hand():
    action = decide(_turn({"to_call": 0, "hole_cards": ["Ah", "As"]}))
    assert action["action"] == "raise"
