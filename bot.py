import argparse, asyncio, logging
from poker.client import PokerClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

def main():
    parser = argparse.ArgumentParser(description="Rule-based poker bot")
    parser.add_argument("--team", required=True, help="Team name")
    parser.add_argument("--invite", required=True, help="Invite code (POKER-XXXX)")
    parser.add_argument("--url", default="ws://localhost:9000", help="Dealer WebSocket URL")
    args = parser.parse_args()

    client = PokerClient(team=args.team, invite=args.invite, url=args.url)
    asyncio.run(client.run())

if __name__ == "__main__":
    main()
