from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

DemoRole = Literal["junior", "senior"]


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[Message] = Field(default_factory=list, max_length=20)


class Citation(BaseModel):
    id: str
    title: str


class ChatResponse(BaseModel):
    answer: str
    intent: str
    citations: list[Citation]
    escalated: bool = False
    mode: Literal["local", "cloud"]
