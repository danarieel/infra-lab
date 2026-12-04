"""Safety filter for tg-autoreply replies."""

import re
from typing import Tuple

from .config import get_config


FORBIDDEN_WORDS = [
    "нейросеть",
    "языковая модель",
    "ии",
    "as an ai",
    "as a language model",
    "i am an ai",
    "я - нейросеть",
    "я языковая модель",
]


# Regex patterns
URL_PATTERN = re.compile(r'https?://\S+|www\.\S+|\S+\.\w{2,}/\S*')
MENTION_PATTERN = re.compile(r'@\w+')
PHONE_PATTERN = re.compile(r'(\+?\d[\d\s\-\(\)]{7,}\d)')
CARD_PATTERN = re.compile(r'\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}')


def check_reply_safety(reply: str) -> Tuple[bool, str]:
    """
    Check if a reply passes safety filters.
    Returns (is_safe, reason_if_unsafe).
    """
    config = get_config()
    
    if not reply or not reply.strip():
        return True, ""
    
    # Check length
    if len(reply) > config.max_reply_chars:
        return False, f"reply too long ({len(reply)} > {config.max_reply_chars})"
    
    # Check for URLs
    if URL_PATTERN.search(reply):
        return False, "contains URL"
    
    # Check for @mentions
    if MENTION_PATTERN.search(reply):
        return False, "contains @mention"
    
    # Check for card-like digit sequences (before phone, since card pattern is more specific)
    if CARD_PATTERN.search(reply):
        return False, "contains card-like number"
    
    # Check for phone-like numbers
    if PHONE_PATTERN.search(reply):
        return False, "contains phone-like number"
    
    # Check for forbidden words (case insensitive)
    reply_lower = reply.lower()
    for word in FORBIDDEN_WORDS:
        if word in reply_lower:
            return False, f"contains forbidden word: {word}"
    
    return True, ""