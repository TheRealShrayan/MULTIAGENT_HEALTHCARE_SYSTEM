from fastapi import APIRouter
from backend.schemas import OnboardRequest, OnboardResponse
from backend.memory import Database

router = APIRouter()


@router.post("/api/onboard", response_model=OnboardResponse)
def onboard(req: OnboardRequest):
    """
    Create or fetch a patient user and start a new consultation session.
    Returns user_id, session_id, and patient profile info.
    """
    db = Database()
    try:
        user_id = db.get_or_create_user(
            name=req.name,
            age=req.age,
            gender=req.gender,
        )
        session_id = db.create_session(
            user_id=user_id,
            title="Web Consultation",
        )
        return OnboardResponse(
            user_id=user_id,
            session_id=session_id,
            name=req.name,
            age=req.age,
            gender=req.gender,
        )
    finally:
        db.close()
