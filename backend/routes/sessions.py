import uuid

from fastapi import APIRouter, Depends, HTTPException

from backend.auth_security import get_current_user_id
from backend.memory import Database

router = APIRouter(tags=["Sessions"])


@router.get("/api/sessions")
def list_user_sessions(
    user_id: str = Depends(get_current_user_id),
):
    """List only the authenticated user's sessions."""
    db = Database()
    try:
        with db.conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, created_at
                FROM sessions
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
            rows = cur.fetchall()

        return [
            {
                "id": str(row[0]),
                "title": row[1],
                "created_at": row[2].isoformat() if row[2] else None,
            }
            for row in rows
        ]
    finally:
        db.close()


@router.post("/api/sessions")
def create_user_session(
    user_id: str = Depends(get_current_user_id),
):
    """Create a new conversation for the authenticated user."""
    db = Database()
    try:
        session_id = db.create_session(
            user_id=user_id,
            title="New Conversation",
        )
        return {
            "id": session_id,
            "title": "New Conversation",
        }
    finally:
        db.close()


@router.get("/api/sessions/{session_id}/messages")
def get_session_messages(
    session_id: str,
    user_id: str = Depends(get_current_user_id),
):
    """Return conversation history only to its owner."""
    try:
        session_id = str(uuid.UUID(session_id))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid session ID.")

    db = Database()
    try:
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

        messages = db.get_messages(session_id) or []
        return [
            {
                "speaker": row[0],
                "agent_name": row[1],
                "message": row[2],
                "created_at": row[3].isoformat() if row[3] else None,
            }
            for row in messages
        ]
    finally:
        db.close()