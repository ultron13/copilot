import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import ASGITransport, AsyncClient

pytestmark = pytest.mark.asyncio


async def test_chat_returns_response_and_updated_board():
    from backend.main import app
    from backend.tests.test_board_api import _token_for

    mock_result = MagicMock()
    mock_result.message = "Done!"
    mock_result.actions = []

    mock_ai = MagicMock()
    mock_ai.structured_chat = AsyncMock(return_value=mock_result)

    with patch("backend.routers.ai.ai", mock_ai):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            token = _token_for("user")
            client.cookies.set("auth_token", token)
            response = await client.post(
                "/api/ai/chat", json={"message": "Hello AI", "history": []}
            )
            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert "updated_board" in data


async def test_chat_forwards_history_to_model():
    from backend.main import app
    from backend.tests.test_board_api import _token_for

    captured_messages = []

    async def capture_chat(messages):
        captured_messages.extend(messages)
        result = MagicMock()
        result.message = "Got it"
        result.actions = []
        return result

    mock_ai = MagicMock()
    mock_ai.structured_chat = AsyncMock(side_effect=capture_chat)

    with patch("backend.routers.ai.ai", mock_ai):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            token = _token_for("user")
            client.cookies.set("auth_token", token)
            await client.post(
                "/api/ai/chat",
                json={
                    "message": "New message",
                    "history": [
                        {"role": "user", "content": "Previous message"},
                        {"role": "assistant", "content": "Previous response"},
                    ],
                },
            )

    assert len(captured_messages) >= 3
    assert captured_messages[0]["role"] == "system"
    assert captured_messages[1] == {"role": "user", "content": "Previous message"}
    assert captured_messages[2] == {"role": "assistant", "content": "Previous response"}
    assert captured_messages[-1]["content"] == "New message"


async def test_chat_applies_card_create_action():
    from backend.main import app
    from backend.tests.test_board_api import _token_for
    from backend import ai as ai_module

    mock_result = MagicMock()
    mock_result.message = "Card created!"
    mock_result.actions = [ai_module.CardCreate(column_id=1, title="New Card", details="")]

    mock_ai = MagicMock()
    mock_ai.structured_chat = AsyncMock(return_value=mock_result)

    with patch("backend.routers.ai.ai", mock_ai):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            token = _token_for("user")
            client.cookies.set("auth_token", token)
            response = await client.post(
                "/api/ai/chat",
                json={"message": "Add a card called 'New Card' to Backlog", "history": []},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["message"] == "Card created!"


async def test_chat_invalid_json_returns_graceful_response():
    from backend.main import app
    from backend.tests.test_board_api import _token_for

    mock_result = MagicMock()
    mock_result.message = "Hello"
    mock_result.actions = []
    mock_result.model_validate = MagicMock(side_effect=Exception("Invalid JSON"))

    mock_ai = MagicMock()
    mock_ai.structured_chat = AsyncMock(return_value=mock_result)

    with patch("backend.routers.ai.ai", mock_ai):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            token = _token_for("user")
            client.cookies.set("auth_token", token)
            response = await client.post("/api/ai/chat", json={"message": "Hello", "history": []})
            assert response.status_code == 200
            data = response.json()
            assert "message" in data


async def test_chat_requires_auth():
    from backend.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/ai/chat", json={"message": "Hello", "history": []})
        assert response.status_code == 401
