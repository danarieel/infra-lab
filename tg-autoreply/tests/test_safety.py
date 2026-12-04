"""Tests for safety filter."""

import pytest
from tg_autoreply.safety import check_reply_safety
from tg_autoreply.config import load_config


@pytest.fixture
def config():
    return load_config()


class TestSafetyFilter:
    """Test safety filter cases."""
    
    def test_url_rejection(self, config):
        """URLs should be rejected."""
        reply = "check out https://example.com"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "URL" in reason
    
    def test_www_url_rejection(self, config):
        """www URLs should be rejected."""
        reply = "visit www.example.com for more"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "URL" in reason
    
    def test_mention_rejection(self, config):
        """@mentions should be rejected."""
        reply = "ask @username about it"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "mention" in reason.lower()
    
    def test_phone_rejection(self, config):
        """Phone-like numbers should be rejected."""
        reply = "call me at +7 999 123 45 67"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "phone" in reason.lower()
    
    def test_card_rejection(self, config):
        """Card-like numbers should be rejected."""
        reply = "card 1234 5678 9012 3456"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "card" in reason.lower()
    
    def test_forbidden_word_neural_network(self, config):
        """Russian 'нейросеть' should be rejected."""
        reply = "я не нейросеть, я человек"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "нейросеть" in reason
    
    def test_forbidden_word_ai_english(self, config):
        """English 'as an AI' should be rejected."""
        reply = "as an AI, I cannot help"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "as an ai" in reason.lower()
    
    def test_forbidden_word_language_model(self, config):
        """Russian 'языковая модель' should be rejected."""
        reply = "я языковая модель"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "языковая модель" in reason
    
    def test_max_length_rejection(self, config):
        """Replies longer than max_reply_chars should be rejected."""
        long_reply = "a" * (config.max_reply_chars + 1)
        is_safe, reason = check_reply_safety(long_reply)
        assert not is_safe
        assert "too long" in reason.lower()
    
    def test_empty_reply_allowed(self, config):
        """Empty replies should be allowed (handled elsewhere)."""
        is_safe, reason = check_reply_safety("")
        assert is_safe
        assert reason == ""
    
    def test_normal_reply_allowed(self, config):
        """Normal replies should be allowed."""
        reply = "здравствуйте, в чем вопрос?"
        is_safe, reason = check_reply_safety(reply)
        assert is_safe
        assert reason == ""
    
    def test_short_numbers_allowed(self, config):
        """Short numbers (4 digits or less) should be allowed."""
        reply = "код 1234"
        is_safe, reason = check_reply_safety(reply)
        assert is_safe
    
    def test_case_insensitive_forbidden_words(self, config):
        """Forbidden words check should be case insensitive."""
        reply = "Я НЕ НЕЙРОСЕТЬ"
        is_safe, reason = check_reply_safety(reply)
        assert not is_safe
        assert "нейросеть" in reason.lower()


class TestModelResponseParsing:
    """Test model response JSON parsing."""
    
    def test_valid_json(self):
        """Valid JSON should parse correctly."""
        from tg_autoreply.models import ModelResponse
        resp = ModelResponse(
            reply="здравствуйте",
            needs_human=False,
            chat_type="stranger",
            confidence=0.9,
            reason="normal greeting"
        )
        assert resp.reply == "здравствуйте"
        assert resp.confidence == 0.9
    
    def test_confidence_clamping(self):
        """Confidence should be clamped to 0-1."""
        from tg_autoreply.models import ModelResponse
        resp = ModelResponse(confidence=1.5)
        assert resp.confidence == 1.0
        
        resp = ModelResponse(confidence=-0.5)
        assert resp.confidence == 0.0
    
    def test_reply_stripping(self):
        """Reply should be stripped of whitespace."""
        from tg_autoreply.models import ModelResponse
        resp = ModelResponse(reply="  hello  ")
        assert resp.reply == "hello"