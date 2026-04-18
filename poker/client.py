import asyncio, json, logging
import websockets
from poker.strategy import decide
from poker.tracker import OpponentTracker

logger = logging.getLogger(__name__)

class PokerClient:
    def __init__(self, team: str, invite: str, url: str):
        self.team = team
        self.invite = invite
        self.url = url
        self.token: str | None = None
        self._ws = None
        self.tracker = OpponentTracker()
        self.tracker.set_hero(team)

    async def _register(self):
        payload = {"type": "register", "team": self.team, "invite": self.invite}
        if self.token:
            payload["token"] = self.token
        await self._ws.send(json.dumps(payload))
        msg = json.loads(await self._ws.recv())
        if msg.get("type") == "registered":
            self.token = msg["token"]
            logger.info("Registered as %s", msg["username"])
        else:
            raise RuntimeError(f"Registration failed: {msg}")

    async def _handle(self, msg: dict):
        t = msg.get("type")
        if t == "turn":
            # Find villain (first non-hero player)
            villain = None
            for p in msg.get("players", []):
                if p.get("username") != self.team:
                    villain = p["username"]
                    break
            if villain:
                msg["opponent_stats"] = self.tracker.get_stats(villain)
            msg["hero_stats"] = self.tracker.get_hero_stats()
            try:
                action = decide(msg)
                await self._ws.send(json.dumps(action))
                logger.info("Action: %s %s", action["action"], action.get("amount", ""))
            except Exception as e:
                logger.error("decide() failed for turn_id=%s: %s", msg.get("turn_id"), e)
        elif t == "cards":
            logger.info("Hole cards: %s", msg["hole_cards"])
        elif t == "showdown":
            logger.info("Showdown: winner=%s pot=%s", msg.get("winner"), msg.get("pot"))
        elif t == "eliminated":
            logger.info("Eliminated at place %s", msg.get("place"))
        elif t == "error":
            logger.warning("Server error: %s", msg.get("text"))
        elif t in ("event", "round_end", "tournament_start", "tournament_over"):
            if t in ("event", "round_end"):
                self.tracker.update(msg)
            logger.debug("Event: %s", msg.get("text", t))
        else:
            logger.debug("Unhandled message type: %s", t)

    async def run(self):
        backoff = 1
        while True:
            try:
                async with websockets.connect(self.url) as ws:
                    self._ws = ws
                    await self._register()
                    backoff = 1
                    async for raw in ws:
                        await self._handle(json.loads(raw))
            except websockets.ConnectionClosed as e:
                logger.warning("Disconnected (%s), reconnecting in %ds...", e, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)
            except Exception as e:
                logger.error("Unexpected error: %s", e)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)
