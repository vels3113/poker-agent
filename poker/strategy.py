from poker.evaluator import hand_rank_percentile
from poker.ranges import preflop_threshold
from poker.strategy_config import CONFIG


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
    pot_odds = to_call / (pot + to_call) if (pot + to_call) > 0 else 0.0

    permitted = {a.split()[0] for a in msg.get("valid_actions", [])}

    def action(a: str, amount: int = 0) -> dict:
        return {"type": "action", "turn_id": turn_id, "action": a, "amount": amount}

    # --- Postflop board texture logic ---
    def board_texture(community):
        suits = [c[1] for c in community]
        ranks = [c[0] for c in community]
        is_monotone = len(set(suits)) == 1 and len(suits) >= 3
        is_paired = len(set(ranks)) < len(ranks)
        is_straight_draw = False
        rank_order = '23456789TJQKA'
        idxs = sorted([rank_order.index(r) for r in ranks if r in rank_order])
        for i in range(len(idxs)-2):
            if idxs[i+2] - idxs[i] <= 4:
                is_straight_draw = True
        return {
            "monotone": is_monotone,
            "paired": is_paired,
            "straight_draw": is_straight_draw
        }

    def hand_potential(hole, community):
        # Simple draw detection: flush or straight draw
        suits = [c[1] for c in hole + community]
        flush_draw = any(suits.count(s) >= 4 for s in set(suits))
        rank_order = '23456789TJQKA'
        all_ranks = [rank_order.index(c[0]) for c in hole + community if c[0] in rank_order]
        all_ranks = sorted(set(all_ranks))
        straight_draw = False
        for i in range(len(all_ranks)-3):
            if all_ranks[i+3] - all_ranks[i] <= 4:
                straight_draw = True
        return {
            "flush_draw": flush_draw,
            "straight_draw": straight_draw
        }

    # Free check
    if to_call == 0:
        # Bet strong hands (value bet ~configurable pot %)
        if strength > CONFIG["postflop"]["value_bet_strength"] and min_raise <= stack:
            if "raise" not in permitted:
                return action("check", 0)
            bet = max(min_raise, int(pot * CONFIG["postflop"]["value_bet_pct"]))
            bet = min(bet, stack)
            return action("raise", bet)
        return action("check", 0)

    # Facing a bet
    if street == "preflop":
        threshold = preflop_threshold(msg.get("position", ""))
        # Adjust threshold based on opponent VPIP/aggression if available
        opp = msg.get("opponent_stats", {})
        vpip = opp.get("vpip", 0.25)
        aggression = opp.get("aggression", 0.5)
        # Loosen up vs. nits (low VPIP), tighten vs. maniacs (high VPIP/aggr)
        adj = 0.0
        if vpip < 0.18:
            adj -= 0.05  # looser vs. nits
        elif vpip > 0.35 or aggression > 0.6:
            adj += 0.05  # tighter vs. maniacs
        threshold = max(0.12, min(0.5, threshold + adj))
        # Raise with very strong hands in late position
        if strength > 0.85 and msg.get("position","") in ("CO","BTN") and "raise" in permitted and min_raise <= stack:
            raise_to = min(min_raise * 2, stack)
            return action("raise", raise_to)
        if strength > threshold + pot_odds + 0.03:
            return action("call", min(to_call, stack))
        else:
            return action("fold", 0)
    elif street in ("flop", "turn", "river"):
        texture = board_texture(community)
        potential = hand_potential(hole, community)
        # Loosen up with strong draws or dry boards
        # Only give draw bonus if board is not paired or monotone
        draw_bonus = CONFIG["postflop"]["draw_bonus"] if (potential["flush_draw"] or potential["straight_draw"]) and not (texture["monotone"] or texture["paired"]) else 0.0
        dry_board_bonus = CONFIG["postflop"]["dry_board_bonus"] if not texture["monotone"] and not texture["paired"] and not texture["straight_draw"] else 0.0
        # Opponent-specific postflop adjustment
        opp = msg.get("opponent_stats", {})
        aggression = opp.get("aggression", 0.5)
        # Loosen up vs. passive, tighten vs. aggressive
        opp_adj = -0.03 if aggression < 0.3 else (0.03 if aggression > 0.7 else 0.0)
        threshold = pot_odds + CONFIG["postflop"]["base_threshold"] - draw_bonus - dry_board_bonus + opp_adj
        # Stack-size awareness: play tighter when short (<15bb), looser when deep (>50bb)
        players = msg.get("players", [])
        num_players = len(players)
        bb = max(1, pot // max(num_players, 2))
        effective_stack = stack // bb
        stack_adj = 0.0
        if effective_stack < 15:
            stack_adj = CONFIG["postflop"]["stack_adj_short"]
        elif effective_stack > 50:
            stack_adj = CONFIG["postflop"]["stack_adj_deep"]
        # Multiway pot awareness: play tighter with more opponents
        multiway_adj = 0.0
        if num_players >= 4:
            multiway_adj = CONFIG["postflop"]["multiway_adj_4plus"]
        elif num_players == 3:
            multiway_adj = CONFIG["postflop"]["multiway_adj_3way"]
        threshold = threshold + stack_adj + multiway_adj
        # Reverse implied odds: fold weak draws on dangerous boards
        dangerous_board = texture["paired"] or texture["monotone"]
        weak_draw = (potential["straight_draw"] or potential["flush_draw"]) and strength < 0.25
        rev_implied_adj = CONFIG["postflop"]["rev_implied_adj"] if dangerous_board and weak_draw else 0.0
        # Blocker effects: loosen up bluffs if holding top-rank blockers on river
        is_river = street == "river"
        top_ranks = {c[0] for c in community[-2:]} if len(community) >= 2 else set()
        hole_ranks = {c[0] for c in hole}
        blocker_bonus = 0.0
        if is_river and (hole_ranks & top_ranks):
            blocker_bonus = CONFIG["postflop"]["blocker_bonus"]
        # Position-aware postflop: play tighter OOP, looser IP
        pos = msg.get("position", "")
        pos_adj = 0.0
        if pos in ("SB", "BB"):
            pos_adj = CONFIG["postflop"]["pos_adj_oop"]
        elif pos in ("CO", "BTN"):
            pos_adj = CONFIG["postflop"]["pos_adj_ip"]
        # Hero image tracking: if hero is very aggressive, tighten up bluffs/calls
        hero = msg.get("hero_stats", {})
        hero_aggr = hero.get("aggression", 0.0)
        hero_vpip = hero.get("vpip", 0.0)
        hero_adj = 0.0
        if hero_aggr > 0.6 or hero_vpip > 0.35:
            hero_adj = CONFIG["postflop"]["hero_adj_loose"]
        elif hero_aggr < 0.2 and hero_vpip < 0.18:
            hero_adj = CONFIG["postflop"]["hero_adj_tight"]
        threshold = threshold + blocker_bonus + pos_adj + hero_adj + rev_implied_adj
        # Require margin for all calls
        if strength > threshold + 0.03:
            # Semi-bluff with draws, value bet with strong hands
            if CONFIG["postflop"]["raise_draws"] and (potential["flush_draw"] or potential["straight_draw"]) and not (texture["monotone"] or texture["paired"]) and "raise" in permitted and min_raise <= stack and stack > 10 * pot:
                raise_to = min(min_raise * 2, stack)
                return action("raise", raise_to)
            return action("call", min(to_call, stack))
        elif strength > pot_odds + 0.03:
            return action("call", min(to_call, stack))
        else:
            return action("fold", 0)
    if strength > pot_odds + 0.15:
        # Strong hand: reraise if very strong, else call
        if strength > 0.75 and min_raise <= stack and street in ("preflop", "flop"):
            if "raise" not in permitted:
                return action("call", min(to_call, stack))
            raise_to = min(min_raise * 2, stack)
            return action("raise", raise_to)
        return action("call", min(to_call, stack))

    if strength > pot_odds:
        return action("call", min(to_call, stack))

    return action("fold", 0)
