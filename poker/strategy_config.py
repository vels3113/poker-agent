# Poker Bot Strategy Config
# Adjust these values to tune the bot's behavior without code changes.

CONFIG = {
    # Preflop
    "preflop": {
        "thresholds": {
            "UTG": 0.32,
            "MP": 0.29,
            "CO": 0.27,
            "BTN": 0.24,
            "SB": 0.20,
            "BB": 0.20
        }
    },
    # Postflop
    "postflop": {
        "base_threshold": 0.15,  # Add to pot odds for default call threshold
        "draw_bonus": 0.10,      # Subtract from threshold if flush/straight draw
        "dry_board_bonus": 0.05, # Subtract if board is dry
        "raise_draws": True,     # Semi-bluff with draws
        "value_bet_strength": 0.75, # Strength to value bet when checked to
        "value_bet_pct": 0.33    # Pot % for value bet
    }
}
