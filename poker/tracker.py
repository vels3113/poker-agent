# poker/tracker.py
"""
OpponentTracker accumulates per-opponent stats (VPIP, aggression) from round_end and event messages.
"""
from collections import defaultdict

class OpponentTracker:
    def __init__(self):
        self.stats = defaultdict(lambda: {"hands": 0, "vpip": 0, "aggr": 0, "vpip_count": 0, "aggr_count": 0})

    def update(self, msg: dict):
        # Update stats from round_end or event messages
        if msg["type"] == "round_end":
            for p in msg.get("players", []):
                name = p["username"]
                self.stats[name]["hands"] += 1
                if p.get("voluntarily_put_in_pot"):
                    self.stats[name]["vpip"] += 1
                if p.get("aggressive_action"):
                    self.stats[name]["aggr"] += 1
        elif msg["type"] == "event":
            # Example: log aggression for bet/raise events
            if msg.get("action") in ("bet", "raise"):
                name = msg.get("username")
                self.stats[name]["aggr"] += 1
                self.stats[name]["aggr_count"] += 1

    def get_stats(self, username: str) -> dict:
        s = self.stats[username]
        hands = max(s["hands"], 1)
        vpip = s["vpip"] / hands
        aggr = s["aggr"] / max(s["aggr_count"], 1)
        return {"vpip": vpip, "aggression": aggr}
