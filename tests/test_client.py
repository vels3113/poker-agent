import json, asyncio, pytest
from unittest.mock import AsyncMock, MagicMock, patch
from poker.client import PokerClient

@pytest.mark.asyncio
async def test_sends_register_on_connect():
    client = PokerClient(team="TestBot", invite="POKER-TEST", url="ws://localhost:9000")
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock(return_value=json.dumps({
        "type": "registered", "username": "testbot", "token": "tok123"
    }))
    client._ws = mock_ws
    await client._register()
    sent = json.loads(mock_ws.send.call_args[0][0])
    assert sent["type"] == "register"
    assert sent["team"] == "TestBot"

@pytest.mark.asyncio
async def test_saves_token_after_registration():
    client = PokerClient(team="TestBot", invite="POKER-TEST", url="ws://localhost:9000")
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock(return_value=json.dumps({
        "type": "registered", "username": "testbot", "token": "tok123"
    }))
    client._ws = mock_ws
    await client._register()
    assert client.token == "tok123"

@pytest.mark.asyncio
async def test_reconnect_sends_token():
    client = PokerClient(team="TestBot", invite="POKER-TEST", url="ws://localhost:9000")
    client.token = "existing-token"
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock(return_value=json.dumps({
        "type": "registered", "username": "testbot", "token": "existing-token"
    }))
    client._ws = mock_ws
    await client._register()
    sent = json.loads(mock_ws.send.call_args[0][0])
    assert sent["token"] == "existing-token"
