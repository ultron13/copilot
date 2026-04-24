import pytest
from httpx import ASGITransport, AsyncClient

pytestmark = pytest.mark.asyncio


class TestPing:
    async def test_ping_returns_response(self):
        from unittest.mock import patch

        from backend.main import app

        async def mock_chat(messages):
            return "4"

        with patch("backend.routers.ai.ai.chat", mock_chat):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post("/api/ai/ping")

        assert response.status_code == 200
        assert response.json()["response"] == "4"


class TestChatFunction:
    async def test_chat_sends_correct_headers(self):
        from unittest.mock import AsyncMock, MagicMock, patch

        from backend import ai

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json = MagicMock(
            return_value={"choices": [{"message": {"content": "Test response"}}]}
        )

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = await ai.chat([{"role": "user", "content": "Hello"}])

        mock_client.post.assert_called_once()
        call_kwargs = mock_client.post.call_args[1]
        assert "Authorization" in call_kwargs["headers"]
        assert call_kwargs["headers"]["Authorization"].startswith("Bearer ")
        assert call_kwargs["json"]["model"] == "openai/gpt-oss-120b"
        assert call_kwargs["json"]["messages"] == [{"role": "user", "content": "Hello"}]
        assert result == "Test response"


async def test_chat_raises_when_key_missing():
    from unittest.mock import patch

    from backend import ai

    with patch("backend.ai.OPENROUTER_API_KEY", ""):
        with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
            await ai.chat([{"role": "user", "content": "Hello"}])
