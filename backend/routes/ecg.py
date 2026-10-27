"""
Lifelink AI — ECG Scanner API
Receives an ECG image, predicts its class,
and saves the analysis against a session owned by the user.
"""

import asyncio
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)

from backend.auth_security import get_current_user_id
from backend.ecg_predictor import predict_ecg_image
from backend.memory import Database

router = APIRouter(tags=["ECG Scanner"])

MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
MODEL_VERSION = "ecg-mobilenetv2-v1"


@router.post("/ecg/predict")
async def predict_ecg(
    session_id: str = Form(...),
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
):
    """Predict an ECG image only for a session owned by the user."""

    db = None

    try:
        # Validate the session ID.
        try:
            session_id = str(uuid.UUID(session_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise HTTPException(
                status_code=400,
                detail="Invalid session ID.",
            ) from exc

        # Validate the uploaded file.
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(
                status_code=415,
                detail="Please upload an image file.",
            )

        image_bytes = await file.read(MAX_IMAGE_SIZE + 1)

        if not image_bytes:
            raise HTTPException(
                status_code=400,
                detail="The uploaded image is empty.",
            )

        if len(image_bytes) > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Image must be 10 MB or smaller.",
            )

        # Connect to the database.
        db = Database()

        # Verify that this session belongs to the authenticated user.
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

        # Run the existing ECG model without blocking the event loop.
        prediction = await asyncio.to_thread(
            predict_ecg_image,
            image_bytes,
        )

        # Save the result while enforcing ownership again in the DB method.
        saved_analysis = db.save_ecg_analysis(
            session_id=session_id,
            predicted_class=prediction["predicted_class"],
            model_score=prediction["model_score"],
            class_scores=prediction["class_scores"],
            model_version=MODEL_VERSION,
            user_id=user_id,
        )

        return {
            "filename": file.filename,
            **saved_analysis,
            "disclaimer": prediction["disclaimer"],
        }

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        # Log the error type without exposing internal details to clients.
        print(f"ECG prediction or persistence failed: {type(exc).__name__}")

        raise HTTPException(
            status_code=500,
            detail="Unable to complete and save the ECG analysis.",
        ) from exc

    finally:
        await file.close()

        if db is not None:
            db.close()