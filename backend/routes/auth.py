import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, HTTPException
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, Field

from backend.memory import Database

router = APIRouter(tags=["Authentication"])


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=1)


@router.post("/api/auth/google")
def google_login(req: GoogleLoginRequest):
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    jwt_secret = os.getenv("JWT_SECRET_KEY")

    if not client_id or not jwt_secret or len(jwt_secret) < 32:
        raise HTTPException(
            status_code=500,
            detail="Authentication environment is not configured.",
        )

    # Verify Google's ID token on the backend.
    try:
        info = id_token.verify_oauth2_token(
            req.credential,
            google_requests.Request(),
            audience=client_id,
        )
    except (ValueError, GoogleAuthError) as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid Google sign-in token.",
        ) from exc

    if info.get("iss") not in {
        "accounts.google.com",
        "https://accounts.google.com",
    }:
        raise HTTPException(status_code=401, detail="Invalid token issuer.")

    email = info.get("email")
    subject = info.get("sub")
    name = info.get("name") or ""

    if not email or not subject or info.get("email_verified") is not True:
        raise HTTPException(
            status_code=401,
            detail="A verified Google account is required.",
        )

    # Find or create the account using Google's stable identity.
    db = Database()
    try:
        user_id = db.get_or_create_google_user(
            email=email,
            name=name,
            auth_provider="google",
            auth_subject=subject,
        )
        user = db.get_user(user_id)
    finally:
        db.close()

    now = datetime.now(timezone.utc)
    app_token = jwt.encode(
        {
            "sub": user_id,
            "iat": now,
            "exp": now + timedelta(hours=8),
        },
        jwt_secret,
        algorithm="HS256",
    )

    return {
        "access_token": app_token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "email": email,
            "name": user["name"] if user else name,
        },
    }