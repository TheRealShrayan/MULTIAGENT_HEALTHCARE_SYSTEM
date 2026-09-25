import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Request, HTTPException
from langchain_core.messages import HumanMessage, AIMessage

from backend.schemas import ChatRequest, ChatResponse
from backend.memory import Database

router = APIRouter()

# Thread pool for blocking LangGraph invocations
_executor = ThreadPoolExecutor(max_workers=4)


def _invoke_workflow(workflow, session_id: str, message: str) -> tuple[str, str]:
    """
    Run the LangGraph multi-agent workflow synchronously.
    Returns (response_text, agent_name).
    Mirrors the exact logic in main.py lines 200-225.
    """
    inputs = {
        "messages": [HumanMessage(content=message)],
        "session_id": session_id,
    }
    config = {"configurable": {"thread_id": session_id}}

    result = workflow.invoke(inputs, config=config)

    messages = result.get("messages", [])
    new_responses = [
        m for m in messages
        if isinstance(m, AIMessage) and getattr(m, "content", None)
    ]

    if new_responses:
        latest = new_responses[-1]
        content = str(latest.content).strip()
        return content, "healthcare"

    return (
        "Thank you for the information. Is there anything else you'd like to share?",
        "healthcare",
    )


@router.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, request: Request):
    """
    Send a message to the Healthcare AI multi-agent system.
    The supervisor routes to the appropriate specialist (heart, medication, general, emergency).
    """
    workflow = request.app.state.workflow

    if not workflow:
        raise HTTPException(status_code=503, detail="Workflow not initialized")
    db = Database()

    db.save_message(
    session_id=req.session_id,
    speaker="user",
    message=req.message,
    agent_name="user",
)

    loop = asyncio.get_event_loop()
    response_text, agent = await loop.run_in_executor(
        _executor,
        _invoke_workflow,
        workflow,
        req.session_id,
        req.message,
    )

    db.save_message(
    session_id=req.session_id,
    speaker="assistant",
    message=response_text,
    agent_name=agent,
)

    return ChatResponse(response=response_text, agent=agent)
