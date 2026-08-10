from fastapi import APIRouter, HTTPException
from backend.memory import Database

router = APIRouter()


@router.get("/api/sessions/user/{user_id}")
def list_user_sessions(user_id: str):
    """List all consultation sessions for a user, newest first."""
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
                "created_at": str(row[2]),
            }
            for row in rows
        ]
    finally:
        db.close()


@router.get("/api/sessions/{session_id}/messages")
def get_session_messages(session_id: str):
    """Retrieve the full chat history for a session."""
    db = Database()
    try:
        messages = db.get_messages(session_id) or []
        return [
            {
                "speaker": row[0],
                "agent_name": row[1],
                "message": row[2],
                "created_at": str(row[3]),
            }
            for row in messages
        ]
    finally:
        db.close()
