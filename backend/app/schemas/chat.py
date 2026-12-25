"""Chat and Ask-AI schemas."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ChatCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def validate_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message text cannot be empty.")
        return cleaned


class ChatMessageOut(BaseModel):
    type: str = "chat"
    id: int
    user_id: int
    username: str
    match_id: str
    text: str
    moderation_status: str
    created_at: str


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    language: str = Field(default="en", max_length=10)

    @field_validator("question")
    @classmethod
    def validate_question(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Question must be at least 2 characters.")
        return cleaned


class AskResponse(BaseModel):
    answer: str
    grounded: bool = True
    source: str = "database"
    language: str = "en"
    facts_used: Optional[List[str]] = None
