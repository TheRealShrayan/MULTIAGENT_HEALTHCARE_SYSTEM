import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Request, HTTPException, Depends
from langchain_core.messages import HumanMessage, AIMessage

from backend.schemas import ChatRequest, ChatResponse
from backend.memory import Database
from backend.auth_security import get_current_user_id

router = APIRouter()
_executor = ThreadPoolExecutor(max_workers=4)



def _invoke_workflow(
    workflow,
    session_id: str,
    message: str,
) -> tuple[str, str, str | None]:
    inputs = {
        "messages": [HumanMessage(content=message)],
        "session_id": session_id,
    }
    config = {"configurable": {"thread_id": session_id}}

    result = workflow.invoke(inputs, config=config)

    if result.get("route") == "ecg_scan":
        return (
            "Opening the ECG scanner. Upload your ECG image there to begin the analysis.",
            "healthcare",
            "open_ecg_scanner",
        )

    messages = result.get("messages", [])
    new_responses = [
        m for m in messages
        if isinstance(m, AIMessage) and getattr(m, "content", None)
    ]

    if new_responses:
        return str(new_responses[-1].content).strip(), "healthcare", None

    return (
        "Thank you for the information. Is there anything else you'd like to share?",
        "healthcare",
        None,
    )



@router.post("/api/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
):
    """Chat only within a session owned by the authenticated user."""

    try:
        session_id = str(uuid.UUID(req.session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid session ID.")

    workflow = getattr(request.app.state, "workflow", None)
    if not workflow:
        raise HTTPException(status_code=503, detail="Workflow not initialized")

    db = Database()
    try:
        # Verify session ownership before reading or modifying conversation state.
        with db.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM sessions
                WHERE id = %s AND user_id = %s
                """,
                (session_id, user_id),
            )
            if cur.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Session not found.",
                )

        db.save_message(
            session_id=session_id,
            speaker="user",
            message=req.message,
            agent_name="user",
        )

        loop = asyncio.get_running_loop()
        response_text, agent,action = await loop.run_in_executor(
            _executor,
            _invoke_workflow,
            workflow,
            session_id,
            req.message,
        )

        db.save_message(
            session_id=session_id,
            speaker="assistant",
            message=response_text,
            agent_name=agent,
        )

        return ChatResponse(

            response=response_text,
            agent=agent,
            action=action,
)
    finally:
        db.close()