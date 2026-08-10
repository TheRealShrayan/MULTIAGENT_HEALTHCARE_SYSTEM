import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.schemas import ReportGenerateRequest, ReportResponse
from backend.memory import Database
from backend.report_generator import HealthReportGenerator

router = APIRouter()


@router.post("/api/report/generate", response_model=ReportResponse)
def generate_report(req: ReportGenerateRequest):
    """
    Generate a Health Report Card (Markdown + PDF) for a session.
    Uses the existing HealthReportGenerator with zero modifications.
    """
    try:
        generator = HealthReportGenerator()
        result = generator.generate_report(req.session_id)
        return ReportResponse(
            session_id=result["session_id"],
            report_markdown=result["report_markdown"],
            pdf_path=result.get("pdf_path"),
            report_data=result.get("report_data"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation failed: {e}")


@router.get("/api/report/{session_id}")
def get_report(session_id: str):
    """Fetch the latest saved report for a session from PostgreSQL."""
    db = Database()
    try:
        report = db.get_health_report(session_id)
        if not report:
            raise HTTPException(status_code=404, detail="No report found for this session")
        return report
    finally:
        db.close()


@router.get("/api/report/download/{session_id}")
def download_report_pdf(session_id: str):
    """Download the generated PDF report file."""
    db = Database()
    try:
        user_info = db.get_user_by_session(session_id) or {}
    finally:
        db.close()

    name = user_info.get("name", "Patient")
    clean_name = "".join(
        c for c in name if c.isalnum() or c in (" ", "_")
    ).rstrip().replace(" ", "_")

    pdf_filename = f"Medical_Report_{clean_name}_{session_id[:8]}.pdf"
    pdf_path = os.path.join("generated_reports", pdf_filename)

    if not os.path.exists(pdf_path):
        raise HTTPException(
            status_code=404,
            detail="PDF not found. Generate the report first.",
        )

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=pdf_filename,
    )
