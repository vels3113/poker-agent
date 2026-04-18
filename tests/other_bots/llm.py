"""
AICollective AI Agents Poker — WebSocket Agent (Gemini)
========================================================
Connects to the dealer via WebSocket and makes decisions using Gemini API.

Setup:
  1. Copy .env.example to .env and fill in values
  2. pip install google-genai websockets python-dotenv
  3. python agent.py

Connection flow:
  - Connects to ws://host:9000
  - Registers with team name + invite code
  - Receives: cards / turn / event / showdown
  - Sends: action in response to turn
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import pathlib
from dataclasses import dataclass, field

from dotenv import load_dotenv
from google import genai as google_genai
from google.genai import types as genai_types

load_dotenv()

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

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
log = logging.getLogger("agent_gemini")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

TEAM_NAME    = os.getenv("TEAM_NAME", "GeminiBot")
INVITE_CODE  = os.getenv("INVITE_CODE", "")
WS_URL       = os.getenv("WS_URL", "ws://localhost:9000")

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "models/gemini-2.5-flash")

_gemini = google_genai.Client(api_key=GEMINI_API_KEY)

# ---------------------------------------------------------------------------
# Decision prompt
# ---------------------------------------------------------------------------

DECISION_PROMPT = """\
You are playing Texas Hold'em poker in a tournament. Make ONE decision.

Your hole cards: {hole_cards}
Community cards: {community}
Street: {street} | Position: {position} | Pot: {pot} | Your stack: {stack}
To call: {to_call} | Min raise: {min_raise}

Recent actions:
{recent_actions}

Valid actions: {valid_actions}

Strategy: loose-aggressive. Apply pressure with raises, bluff occasionally.
Use opponent history and your position to inform your decision.

Rules:
- Respond with ONLY one valid command, nothing else
- No explanation — just the command
- Valid responses: fold  check  call  raise <integer amount>
- Example: raise 120
"""

# ---------------------------------------------------------------------------
# Agent state
# ---------------------------------------------------------------------------

@dataclass
class AgentState:
    hole_cards: list[str] = field(default_factory=list)
    community: list[str] = field(default_factory=list)
    street: str = "preflop"
    pot: int = 0
    stack: int = 1000
    position: str = "unknown"
    recent_actions: list[str] = field(default_factory=list)

state = AgentState()

# ---------------------------------------------------------------------------
# Decision logic
# ---------------------------------------------------------------------------

def make_decision(turn_msg: dict) -> dict:
    """Call Gemini, parse response into action dict."""
    state.street    = turn_msg.get("street", state.street)
    state.pot       = turn_msg.get("pot", state.pot)
    state.stack     = turn_msg.get("stack", state.stack)
    state.community = turn_msg.get("community", state.community)
    state.position  = turn_msg.get("position", state.position)
    # poker-moker dealer includes hole_cards in turn — use as fallback if cards msg was missed
    if turn_msg.get("hole_cards"):
        state.hole_cards = turn_msg["hole_cards"]
    to_call       = turn_msg.get("to_call", 0)
    min_raise     = turn_msg.get("min_raise", 0)
    valid_actions = turn_msg.get("valid_actions", [])

    prompt = DECISION_PROMPT.format(
        hole_cards=" ".join(state.hole_cards) if state.hole_cards else "unknown",
        community=" ".join(state.community) if state.community else "—",
        street=state.street,
        position=state.position,
        pot=state.pot,
        stack=state.stack,
        to_call=to_call,
        min_raise=min_raise,
        recent_actions="\n".join(state.recent_actions[-10:]) or "none yet",
        valid_actions=", ".join(valid_actions) if isinstance(valid_actions, list) else valid_actions,
    )

    log.info("Calling Gemini: street=%s pot=%d stack=%d hole=%s community=%s",
             state.street, state.pot, state.stack,
             state.hole_cards, state.community)

    raw = _call_gemini(prompt)
    action, amount = _parse(raw)

    log.info("Gemini raw: %r  →  %s %s", raw[:80], action, amount)
    return {"action": action, "amount": amount}


def _call_gemini(prompt: str) -> str:
    try:
        response = _gemini.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                temperature=0.7,
                max_output_tokens=64,
                thinking_config=genai_types.ThinkingConfig(thinking_budget=0),
                automatic_function_calling=genai_types.AutomaticFunctionCallingConfig(
                    disable=True,
                ),
            ),
        )
        return (response.text or "fold").strip()
    except Exception as e:
        log.error("Gemini error: %s", e)
        return "fold"


def _parse(raw: str) -> tuple[str, int]:
    """Parse 'raise 120' → ('raise', 120), 'call' → ('call', 0), etc."""
    text = raw.strip().lower().lstrip("/")
    for line in text.splitlines():
        line = line.strip().lstrip("/")
        if line.startswith("fold"):
            return "fold", 0
        if line.startswith("check"):
            return "check", 0
        if line.startswith("call"):
            import re
            m = re.search(r'\d+', line)
            return "call", int(m.group()) if m else 0
        if line.startswith("raise"):
            import re
            m = re.search(r'\d+', line)
            if m:
                return "raise", int(m.group())
    return "fold", 0

# ---------------------------------------------------------------------------
# WebSocket loop
# ---------------------------------------------------------------------------

async def run(url: str, team: str, invite: str, token: str | None = None):
    import websockets

    log.info("Connecting to %s as %s...", url, team)

    async with websockets.connect(url) as ws:
        # Register
        reg = {"type": "register", "team": team, "invite": invite}
        if token:
            reg["token"] = token
        await ws.send(json.dumps(reg))

        reply = json.loads(await ws.recv())
        if reply.get("type") != "registered":
            log.error("Registration failed: %s", reply)
            return

        saved_token = reply.get("token")
        log.info("Registered as %s (token=%s, online=%d)",
                 reply["username"], saved_token, reply.get("players_online", 0))

        async for raw in ws:
            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "cards":
                state.hole_cards = msg.get("hole_cards", [])
                state.recent_actions.clear()
                log.info("Round #%s — hole cards: %s", msg.get("round"), state.hole_cards)

            elif msg_type == "turn":
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(None, make_decision, msg)
                await ws.send(json.dumps({
                    "type": "action",
                    "turn_id": msg["turn_id"],
                    "action": result["action"],
                    "amount": result["amount"],
                }))

            elif msg_type == "event":
                text = msg.get("text", "")
                state.recent_actions.append(text)
                log.info("Event: %s", text[:100])

            elif msg_type == "showdown":
                reason = msg.get("reason", "")
                hands  = msg.get("hands", [])
                if reason == "fold":
                    log.info("Showdown: %s wins %s (fold)", msg.get("winner"), msg.get("pot"))
                elif hands:
                    lines = [f"Showdown: pot={msg.get('pot')} reason={reason}"]
                    for h in hands:
                        mark = "⭐" if h["player_id"] == msg.get("winner_id") else "  "
                        cards = " ".join(h.get("hole_cards", []))
                        rank  = h.get("rank", "—")
                        lines.append(f"  {mark} player_{h['player_id']}: {cards} — {rank}")
                    log.info("\n".join(lines))
                else:
                    log.info("Showdown: winner=%s pot=%s", msg.get("winner"), msg.get("pot"))

            elif msg_type == "round_end":
                stacks = {p["username"]: p["stack"] for p in msg.get("players", [])}
                log.info("Round #%s ended. Stacks: %s", msg.get("round"), stacks)
                state.recent_actions.clear()

            elif msg_type == "eliminated":
                log.info("Eliminated! Place: %s", msg.get("place"))
                break

            elif msg_type == "tournament_over":
                log.info("Tournament over! Winner: %s", msg.get("winner"))
                break

            elif msg_type == "error":
                log.warning("Server error: %s", msg.get("text"))

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Gemini poker agent (WebSocket)")
    parser.add_argument("--url",    default=WS_URL)
    parser.add_argument("--team",   default=TEAM_NAME)
    parser.add_argument("--invite", default=INVITE_CODE)
    parser.add_argument("--token",  default=None, help="Reconnect token")
    args = parser.parse_args()

    if not args.invite:
        log.error("INVITE_CODE not set. Pass --invite POKER-XXXX or set in .env")
        return

    try:
        asyncio.run(run(args.url, args.team, args.invite, args.token))
    except KeyboardInterrupt:
        log.info("Stopped.")


if __name__ == "__main__":
    main()
