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
        "draw_bonus": 0.05,      # Subtract from threshold if flush/straight draw
        "dry_board_bonus": 0.05, # Subtract if board is dry
        "raise_draws": True,     # Semi-bluff with draws
        "value_bet_strength": 0.9, # Strength to value bet when checked to
        "value_bet_pct": 0.33,   # Pot % for value bet
        # New adjustments for advanced logic
        "stack_adj_short": 0.05,     # Play tighter if <15bb
        "stack_adj_deep": -0.03,     # Play looser if >50bb
        "multiway_adj_3way": 0.04,   # Tighter in 3-way pots
        "multiway_adj_4plus": 0.08,  # Much tighter in 4+ way pots
        "rev_implied_adj": 0.07,     # Fold weak draws on dangerous boards
        "blocker_bonus": -0.02,      # Slightly more likely to bluff/call with blockers
        "pos_adj_oop": 0.04,         # Tighter out of position
        "pos_adj_ip": -0.03,         # Looser in position
        "hero_adj_loose": 0.04,      # Play tighter if hero is loose/aggressive
        "hero_adj_tight": -0.03      # Play looser if hero is tight/passive
    }
}
