"""Pydantic models for tg-autoreply."""

from pydantic import BaseModel, Field, field_validator
from typing import Literal


class ModelResponse(BaseModel):
    """Model response from OpenRouter."""
    reply: str = ""
    needs_human: bool = False
    chat_type: Literal["stranger", "pitch", "other"] = "other"
    confidence: float = 0.0
    reason: str = ""

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))

    @field_validator("reply")
    @classmethod
    def validate_reply(cls, v: str) -> str:
        return v.strip()


class ChatInfo(BaseModel):
    """Chat information."""
    chat_id: int
    title: str | None = None
    username: str | None = None
    mode: Literal["review", "auto"] = "review"
    blocked: bool = False
    bot_replies_in_a_row: int = 0


class DraftInfo(BaseModel):
    """Draft information."""
    id: int
    chat_id: int
    in_msg_id: int
    reply: str
    created_ts: int
    status: Literal["pending", "sent", "expired", "skipped", "edited"]
    dm_msg_id: int | None = None


class ScheduledSend(BaseModel):
    """Scheduled send information."""
    id: int
    chat_id: int
    text: str
    send_at: int
    status: Literal["pending", "sent", "failed", "cancelled"]
    business_connection_id: str
    created_ts: int


class BusinessConnectionInfo(BaseModel):
    """Business connection information."""
    id: str
    user_id: int
    can_reply: bool
    is_enabled: bool