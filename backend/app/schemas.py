"""Shared request/response models and the API envelope  {success, data, error}."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


def ok(data: Any) -> dict:
    return {"success": True, "data": data, "error": None}


def fail(code: str, message: str) -> dict:
    return {"success": False, "data": None, "error": {"code": code, "message": message}}


class ChecklistRequest(BaseModel):
    company: str = Field(..., max_length=100)        # a name or a ticker
    persona: str

    @field_validator("company")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("company must not be empty")
        return v


class Holding(BaseModel):
    company: str = Field(..., max_length=100)        # a name or a ticker
    shares: Optional[float] = Field(default=None, gt=0, le=1e12, allow_inf_nan=False)

    @field_validator("company")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("company must not be empty")
        return v


class PortfolioRequest(BaseModel):
    holdings: list[Holding] = Field(..., min_length=1, max_length=15)


class DebateRequest(BaseModel):
    topic: str = Field(..., max_length=500)
    persona_a: str
    persona_b: str

    @field_validator("topic")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("topic must not be empty")
        return v


class CompareRequest(BaseModel):
    question: str = Field(..., max_length=500)
    personas: list[str] = Field(..., min_length=2, max_length=3)

    @field_validator("question")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question must not be empty")
        return v


class ChatRequest(BaseModel):
    query: str = Field(..., max_length=2000)
    persona: str = "auto"                    # "auto" or an id from GET /personas
    session_id: Optional[str] = Field(default=None, max_length=128)        # the browser's anonymous id
    conversation_id: Optional[str] = Field(default=None, max_length=64)    # continue this chat

    @field_validator("query")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("query must not be empty")
        return v
