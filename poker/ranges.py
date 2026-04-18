# Position-aware preflop threshold table
# Positions: UTG, MP, CO, BTN, SB, BB

from poker.strategy_config import CONFIG

def preflop_threshold(position: str) -> float:
    """Return the minimum hand strength to open from a given position."""
    return CONFIG["preflop"]["thresholds"].get(position.upper(), 0.30)
