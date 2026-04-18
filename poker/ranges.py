# Position-aware preflop threshold table
# Positions: UTG, MP, CO, BTN, SB, BB

_POSITION_THRESHOLDS = {
    "UTG": 0.32,  # tightest
    "MP": 0.29,
    "CO": 0.27,
    "BTN": 0.24,  # loosest
    "SB": 0.26,
    "BB": 0.20,   # BB gets discount
}

def preflop_threshold(position: str) -> float:
    """Return the minimum hand strength to open from a given position."""
    return _POSITION_THRESHOLDS.get(position.upper(), 0.30)
