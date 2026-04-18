from poker.ranges import preflop_threshold
import pytest

def test_threshold_order():
    assert preflop_threshold("UTG") >= preflop_threshold("MP")
    assert preflop_threshold("MP") >= preflop_threshold("CO")
    assert preflop_threshold("CO") >= preflop_threshold("BTN")
    assert preflop_threshold("BTN") >= preflop_threshold("BB")

def test_threshold_values():
    assert preflop_threshold("UTG") == 0.32
    assert preflop_threshold("BTN") == 0.24
    assert preflop_threshold("BB") == 0.20
    assert preflop_threshold("unknown") == 0.30
