from pydantic import BaseModel
from typing import Optional


# ============================================================
# Onboarding
# ============================================================

class OnboardRequest(BaseModel):
    name: str
    age: int
    gender: str  # Male, Female, Other


class OnboardResponse(BaseModel):
    user_id: str
    session_id: str
    name: str
    age: int
    gender: str


# ============================================================
# Chat
# ============================================================

class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    response: str
    agent: str = "healthcare"
    action: str | None = None


# ============================================================
# Reports
# ============================================================

class ReportGenerateRequest(BaseModel):
    session_id: str


class ReportResponse(BaseModel):
    session_id: str
    report_markdown: str
    pdf_path: Optional[str] = None
    report_data: Optional[dict] = None


# ============================================================
# Voice
# ============================================================

class TTSRequest(BaseModel):
    text: str


class STTResponse(BaseModel):
    text: str


# ============================================================
# Sessions
# ============================================================

class SessionInfo(BaseModel):
    id: str
    title: str
    created_at: str


class MessageInfo(BaseModel):
    speaker: str
    agent_name: Optional[str] = None
    message: str
    created_at: str
