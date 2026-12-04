"""Tests for model client with mocked OpenRouter."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from tg_autoreply.model_client import ModelClient
from tg_autoreply.models import ModelResponse


class MockResponse:
    def __init__(self, status_code, json_data):
        self.status_code = status_code
        self._json_data = json_data
    
    def json(self):
        return self._json_data
    
    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("Error", request=MagicMock(), response=self)


@pytest.fixture
def model_client():
    with patch("tg_autoreply.model_client.get_config") as mock_config, \
         patch("tg_autoreply.model_client.get_env") as mock_env:
        mock_config.return_value.models.models = ["test-model:free"]
        mock_config.return_value.models.model_timeout_seconds = 5
        mock_env.return_value = {"OPENROUTER_API_KEY": "test-key"}
        client = ModelClient()
        client._system_prompt = "Test prompt {STYLE_EXAMPLES}"
        client._style_examples = []
        return client


class TestModelClient:
    @pytest.mark.asyncio
    async def test_json_extraction_from_fenced(self, model_client):
        text = "```json\n{\"reply\": \"test\", \"needs_human\": false}\n```"
        result = model_client._extract_json(text)
        assert result == {"reply": "test", "needs_human": False}
    
    @pytest.mark.asyncio
    async def test_json_extraction_with_garbage(self, model_client):
        text = 'Some text before {"reply": "test", "needs_human": false} and after'
        result = model_client._extract_json(text)
        assert result == {"reply": "test", "needs_human": False}
    
    @pytest.mark.asyncio
    async def test_json_extraction_invalid(self, model_client):
        text = "not json at all"
        result = model_client._extract_json(text)
        assert result is None

    @pytest.mark.asyncio
    async def test_successful_model_call(self, model_client):
        content_json = r'{"reply": "hello", "needs_human": false, "chat_type": "stranger", "confidence": 0.9, "reason": "test"}'
        mock_response = MockResponse(200, {
            "choices": [{
                "message": {
                    "content": content_json
                }
            }]
        })
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await model_client._call_model("test-model", "sys", "user")
            assert result is not None
            assert result.reply == "hello"
            assert result.needs_human is False
            assert result.confidence == 0.9
    
    @pytest.mark.asyncio
    async def test_rate_limit_triggers_fallback(self, model_client):
        mock_response = MockResponse(429, {"error": "rate limited"})
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await model_client._call_model("test-model", "sys", "user")
            assert result is None
    
    @pytest.mark.asyncio
    async def test_server_error_triggers_fallback(self, model_client):
        mock_response = MockResponse(500, {"error": "server error"})
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await model_client._call_model("test-model", "sys", "user")
            assert result is None
    
    @pytest.mark.asyncio
    async def test_empty_response_returns_none(self, model_client):
        mock_response = MockResponse(200, {
            "choices": [{"message": {"content": ""}}]
        })
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await model_client._call_model("test-model", "sys", "user")
            assert result is None
    
    @pytest.mark.asyncio
    async def test_invalid_json_returns_none(self, model_client):
        mock_response = MockResponse(200, {
            "choices": [{"message": {"content": "not valid json"}}]
        })
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await model_client._call_model("test-model", "sys", "user")
            assert result is None
    
    @pytest.mark.asyncio
    async def test_timeout_returns_none(self, model_client):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.TimeoutException("timeout")
            result = await model_client._call_model("test-model", "sys", "user")
            assert result is None
    
    @pytest.mark.asyncio
    async def test_fallback_across_models(self, model_client):
        model_client.config.models.models = ["model1:free", "model2:free"]
        call_count = 0
        
        async def mock_post_func(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return MockResponse(500, {"error": "server error"})
            return MockResponse(200, {
                "choices": [{
                    "message": {
                        "content": r'{"reply": "fallback works", "needs_human": false, "chat_type": "other", "confidence": 0.8, "reason": "fallback"}'
                    }
                }]
            })
        
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = mock_post_func
            result = await model_client.generate_reply(123, [], "test")
            assert result is not None
            assert result.reply == "fallback works"
            assert call_count == 2


class TestModelResponseValidation:
    def test_confidence_clamping(self):
        resp = ModelResponse(confidence=1.5)
        assert resp.confidence == 1.0
        resp = ModelResponse(confidence=-0.3)
        assert resp.confidence == 0.0
    
    def test_reply_stripping(self):
        resp = ModelResponse(reply="  hello world  ")
        assert resp.reply == "hello world"
    
    def test_default_values(self):
        resp = ModelResponse()
        assert resp.reply == ""
        assert resp.needs_human is False
        assert resp.chat_type == "other"
        assert resp.confidence == 0.0
        assert resp.reason == ""

    def test_persona_prompt_contains_chelovek(self):
        """Test that persona prompt contains 'человек' and doesn't contain old style examples."""
        # Direct test: verify the prompt file contains the persona text
        from pathlib import Path
        prompt_path = Path(__file__).parent.parent / "prompts" / "personal.txt"
        content = prompt_path.read_text(encoding="utf-8")
        
        # Verify persona text is in the prompt
        assert "человек" in content
        assert "валар моргулис" in content
        assert "человек слушает" in content
        
        # Verify old style examples are NOT in the prompt
        assert "здравствуйте" not in content
        assert "трейдингом не занимаюсь" not in content
        
        # Verify the prompt has the new sections
        assert "КАК Я ПИШУ (образ: Джакен Хгар" in content
        assert "ПРИМЕРЫ МОЕГО СТИЛЯ:" in content
        assert "у человека нет имени" in content
        assert "валар моргулис" in content