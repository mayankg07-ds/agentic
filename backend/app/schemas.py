"""Shared request/response models and the API envelope  {success, data, error}."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


def ok(data: Any) -> dict:
    return {"success": True, "data": data, "error": None}


def fail(code: str, message: str) -> dict:
    return {"success": False, "data": None, "error": {"code": code, "message": message}}


class ChatRequest(BaseModel):
    query: str = Field(..., max_length=2000)
    persona: str = "auto"                    # "buffett" | "auto" (more personas in Checkpoint 4)
    session_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator("query")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("query must not be empty")
        return v
