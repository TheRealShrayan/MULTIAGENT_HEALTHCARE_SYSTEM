import os
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from backend.auth_security import get_current_user_id
from backend.schemas import ReportGenerateRequest, ReportResponse
from backend.memory import Database
from backend.report_generator import HealthReportGenerator

router = APIRouter(tags=["Reports"])


def normalize_session_id(session_id: str) -> str:
    """Validate and normalize a session UUID."""
    try:
        return str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid session ID.",
        ) from exc


def verify_session_owner(db: Database, session_id: str, user_id: str):
    """Allow access only when the authenticated user owns the session."""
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


@router.post("/api/report/generate", response_model=ReportResponse)
def generate_report(
    req: ReportGenerateRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
):
    """Generate a report only for a session owned by the current user."""
    session_id = normalize_session_id(req.session_id)
    db = None
    generator = None

    try:
        db = Database()
        verify_session_owner(db, session_id, user_id)

        llm = getattr(request.app.state, "llm", None)
        generator = HealthReportGenerator(llm=llm)
        result = generator.generate_report(session_id)

        return ReportResponse(
            session_id=result["session_id"],
            report_markdown=result["report_markdown"],
            pdf_path=result.get("pdf_path"),
            report_data=result.get("report_data"),
        )

    except HTTPException:
        raise
    except Exception as exc:
        print(f"Report generation failed: {type(exc).__name__}")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate the health report.",
        ) from exc
    finally:
        if generator is not None:
            generator.close()
        if db is not None:
            db.close()


@router.get("/api/report/{session_id}")
def get_report(
    session_id: str,
    user_id: str = Depends(get_current_user_id),
):
    """Retrieve a saved report only if the user owns its session."""
    session_id = normalize_session_id(session_id)
    db = Database()

    try:
        verify_session_owner(db, session_id, user_id)

        report = db.get_health_report(session_id)
        if not report:
            raise HTTPException(
                status_code=404,
                detail="No report found for this session.",
            )

        return report
    finally:
        db.close()


@router.get("/api/report/download/{session_id}")
def download_report_pdf(
    session_id: str,
    user_id: str = Depends(get_current_user_id),
):
    """Download a report only if the user owns its session."""
    session_id = normalize_session_id(session_id)
    db = Database()

    try:
        verify_session_owner(db, session_id, user_id)
        user_info = db.get_user(user_id) or {}
    finally:
        db.close()

    name = user_info.get("name") or "Patient"
    clean_name = "".join(
        c for c in name if c.isalnum() or c in (" ", "_")
    ).rstrip().replace(" ", "_")

    pdf_filename = f"Medical_Report_{clean_name}_{session_id[:8]}.pdf"
    pdf_path = os.path.join("generated_reports", pdf_filename)

    if not os.path.isfile(pdf_path):
        raise HTTPException(
            status_code=404,
            detail="PDF not found. Generate the report first.",
        )

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=pdf_filename,
    )