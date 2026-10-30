"""
Healthcare AI Agent — FastAPI Backend Server
=============================================
Wraps the existing LangGraph multi-agent workflow behind REST endpoints.
No existing project files are modified.
"""

import sys
import os

# Ensure project root is importable (for memory, graph, tools, voice, etc.)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()


# ============================================================
# Lifespan — initialize heavy resources once at startup
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load LLM, LangGraph workflow, and STT engine at startup."""
    from langchain_groq import ChatGroq
    from backend.graph import create_workflow
    from voice.stt import STTEngine

    print("\n" + "=" * 60)
    print("[*] Initializing Healthcare AI Backend...")
    print("=" * 60)

    # 1. LLM
    llm = ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0.0,
        max_retries=3,
    )
    app.state.llm = llm
    print("[OK] Groq LLM ready (gpt-oss-120b)")

    # 2. LangGraph workflow (reused across all requests — InMemorySaver keeps state)
    app.state.workflow = create_workflow(llm=llm)
    print("[OK] LangGraph multi-agent workflow compiled")

    # 3. Faster-Whisper STT engine (loaded once, reused for all /api/stt calls)
    app.state.stt_engine = STTEngine()
    print("[OK] Faster-Whisper STT engine ready")

    print("=" * 60)
    print("[LIVE] Healthcare AI Backend is LIVE on http://localhost:8000")
    print("=" * 60 + "\n")

    yield  # App runs

    print("\n[STOP] Shutting down Healthcare AI Backend...")


# ============================================================
# FastAPI App
# ============================================================

app = FastAPI(
    title="Healthcare AI Agent API",
    version="1.0.0",
    description="REST API for the AI Multi-Agent Healthcare System",
    lifespan=lifespan,
)

# CORS — allow React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Register Routers
# ============================================================

from backend.routes.onboarding import router as onboarding_router
from backend.routes.chat import router as chat_router
from backend.routes.reports import router as reports_router
from backend.routes.hospitals import router as hospitals_router
from backend.routes.voice import router as voice_router
from backend.routes.sessions import router as sessions_router
from backend.routes.ecg import router as ecg_router
from backend.routes.auth import router as auth_router


app.include_router(onboarding_router, tags=["Onboarding"])
app.include_router(chat_router, tags=["Chat"])
app.include_router(reports_router, tags=["Reports"])
app.include_router(hospitals_router, tags=["Hospitals"])
app.include_router(voice_router, tags=["Voice"])
app.include_router(sessions_router, tags=["Sessions"])
app.include_router(ecg_router, prefix="/api")
app.include_router(auth_router)


# ============================================================
# Health Check
# ============================================================

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "Healthcare AI Agent"}


# ============================================================
# Run
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.server:app", host="0.0.0.0", port=8000, reload=False)