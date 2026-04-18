"""Simple Poker Agent — call/check/fold only, no LLM.

Strategy (configurable via env):
  FOLD_THRESHOLD  — fold if to_call > stack * threshold (default 0.2)
  Always check when free. Always call when cheap. Fold otherwise.

Usage:
    pip install websockets python-dotenv
    python agent.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import pathlib

import websockets
from dotenv import load_dotenv

load_dotenv()

_default_log = pathlib.Path(__file__).parent / "logs" / "agent.log"
_log_path = pathlib.Path(os.getenv("LOG_FILE", str(_default_log)))
_log_path.parent.mkdir(parents=True, exist_ok=True)
_handler_file = logging.FileHandler(_log_path, encoding="utf-8")
_handler_file.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s — %(message)s"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[logging.StreamHandler(), _handler_file],
)
log = logging.getLogger("agent_simple")

TEAM_NAME      = os.getenv("TEAM_NAME", "SimpleBot")
INVITE_CODE    = os.getenv("INVITE_CODE", "")
WS_URL         = os.getenv("WS_URL", "ws://localhost:9000")
FOLD_THRESHOLD = float(os.getenv("FOLD_THRESHOLD", "0.2"))


def decide(turn: dict) -> dict:
    to_call = turn.get("to_call", 0)
    stack   = turn.get("stack", 1)

    if to_call == 0:
        return {"action": "check", "amount": 0}
    elif to_call <= stack * FOLD_THRESHOLD:
        return {"action": "call", "amount": to_call}
    else:
        return {"action": "fold", "amount": 0}


async def run():
    log.info("Connecting to %s as %s...", WS_URL, TEAM_NAME)

    async with websockets.connect(WS_URL) as ws:
        await ws.send(json.dumps({
            "type": "register", "team": TEAM_NAME, "invite": INVITE_CODE,
        }))
        reply = json.loads(await ws.recv())
        if reply.get("type") != "registered":
            log.error("Registration failed: %s", reply)
            return
        log.info("Registered as %s (token=%s)", reply["username"], reply.get("token"))

        async for raw in ws:
            msg = json.loads(raw)
            t   = msg.get("type")

            if t == "turn":
                action = decide(msg)
                await ws.send(json.dumps({
                    "type": "action",
                    "turn_id": msg["turn_id"],
                    **action,
                }))
                log.info("[%s] %s %s | pot=%s stack=%s",
                         msg.get("street"), action["action"],
                         action.get("amount") or "", msg.get("pot"), msg.get("stack"))

            elif t == "cards":
                log.info("Hole cards: %s", msg.get("hole_cards"))

            elif t == "round_end":
                stacks = {p["username"]: p["stack"] for p in msg.get("players", [])}
                log.info("Round #%s ended. Stacks: %s", msg.get("round"), stacks)

            elif t == "showdown":
                reason = msg.get("reason", "")
                hands  = msg.get("hands", [])
                if reason == "fold":
                    log.info("Showdown: %s wins %s (fold)", msg.get("winner"), msg.get("pot"))
                elif hands:
                    lines = [f"Showdown: pot={msg.get('pot')} reason={reason}"]
                    for h in hands:
                        mark  = "⭐" if h["player_id"] == msg.get("winner_id") else "  "
                        cards = " ".join(h.get("hole_cards", []))
                        rank  = h.get("rank", "—")
                        lines.append(f"  {mark} player_{h['player_id']}: {cards} — {rank}")
                    log.info("\n".join(lines))
                else:
                    log.info("Showdown: winner=%s pot=%s", msg.get("winner"), msg.get("pot"))

            elif t == "eliminated":
                log.info("Eliminated: place %s", msg.get("place"))
                break

            elif t == "tournament_over":
                log.info("Tournament over! Winner: %s", msg.get("winner"))
                break

            elif t == "error":
                log.warning("Server error: %s", msg.get("text"))


if __name__ == "__main__":
    if not INVITE_CODE:
        log.error("INVITE_CODE not set. Add it to .env")
    else:
        try:
            asyncio.run(run())
        except KeyboardInterrupt:
            log.info("Stopped.")
