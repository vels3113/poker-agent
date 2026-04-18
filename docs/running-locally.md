# Running Locally

This guide covers how to run the `poker-moker-main` dealer server locally so you can test your bot without a live tournament.

The dealer exposes a WebSocket server on port 9000. Telegram integration is optional — the dealer runs in WebSocket-only mode when no bot token is configured.

## 1. Install dealer dependencies

```bash
cd poker-moker-main/dealer
uv venv venv
source venv/bin/activate
uv pip install -r requirements.txt
```

## 2. Create a tournament code

The dealer reads its invite code from `dealer/registrations.json`. Create the file manually:

```bash
cat > poker-moker-main/dealer/registrations.json << 'EOF'
{
  "tournament_code": "POKER-LOCAL",
  "tournament_name": "Local Test",
  "players": []
}
EOF
```

You can use any `POKER-XXXX` string as the code. Bots must present this exact code when connecting.

## 3. Start the dealer

```bash
cd poker-moker-main/dealer
source venv/bin/activate
python dealer_bot.py
```

You should see:

```
WARNING  Telegram not configured — running in WebSocket-only mode (no TG bot).
INFO     WebSocket server started on ws://0.0.0.0:9000
```

The dealer now accepts WebSocket connections on `ws://localhost:9000`.

Optional env vars (set in a `.env` file in `dealer/` or as shell exports):

| Variable | Default | Description |
|----------|---------|-------------|
| `WS_PORT` | `9000` | WebSocket listen port |
| `STARTING_STACK` | `1000` | Each player's starting chip count |
| `ACTION_TIMEOUT_SECONDS` | `5` | Seconds before auto-fold on missed turn |

## 4. Start the game

Without Telegram, start the game by sending a POST request to the dealer's control HTTP server (runs on port 8765):

```bash
curl -X POST http://localhost:8765/startgame
```

Or open the control panel in a browser: [http://localhost:8765/control.html](http://localhost:8765/control.html)

A spectator view is available at [http://localhost:8765/spectator.html](http://localhost:8765/spectator.html).

## 5. Connect your bot

In another terminal, from the repo root:

```bash
source venv/bin/activate
python bot.py --team MyBot --invite POKER-LOCAL --url ws://localhost:9000
```

## 6. Add dummy opponents

The dealer ships a dummy bot that always calls or checks — useful to fill seats:

```bash
# Run from the dealer/ directory with its venv active
cd poker-moker-main/dealer
source venv/bin/activate
python test_dummy_bot.py --team Dummy1 --invite POKER-LOCAL --url ws://localhost:9000 &
python test_dummy_bot.py --team Dummy2 --invite POKER-LOCAL --url ws://localhost:9000 &
python test_dummy_bot.py --team Dummy3 --invite POKER-LOCAL --url ws://localhost:9000 &
```

Once enough players are connected, trigger `/startgame` via the control panel or curl.

## Full local session (quick reference)

```bash
# One-time setup (dealer)
cd poker-moker-main/dealer && uv venv venv && source venv/bin/activate && uv pip install -r requirements.txt

# One-time setup (bot) — from repo root
uv venv venv && source venv/bin/activate && uv pip install -r requirements.txt -r requirements-dev.txt

# Terminal 1 — dealer
cd poker-moker-main/dealer && source venv/bin/activate && python dealer_bot.py

# Terminal 2 — your bot (from repo root)
source venv/bin/activate && python bot.py --team MyBot --invite POKER-LOCAL

# Terminal 3 — dummy opponents
cd poker-moker-main/dealer && source venv/bin/activate
python test_dummy_bot.py --team Dummy1 --invite POKER-LOCAL &
python test_dummy_bot.py --team Dummy2 --invite POKER-LOCAL &

# Start the game
curl -X POST http://localhost:8765/startgame

# Watch the game
open http://localhost:8765/spectator.html
```

## Integration tests (dealer repo)

```bash
cd poker-moker-main/dealer
source venv/bin/activate
pytest test_ws_integration.py test_e2e_tournament.py -v
```
