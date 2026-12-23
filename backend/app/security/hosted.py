"""Hosted accounts use the configured project's authenticated user endpoint."""
import uuid
from typing import Annotated

import httpx
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials

from app.config import get_settings
from app.security.auth import bearer_scheme
from app.utils.errors import AuthenticationError


def verified_identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> tuple[uuid.UUID, str]:
    settings = get_settings()
    url = settings.supabase_url.rstrip("/")
    if not credentials or not url.startswith("https://") or not settings.supabase_publishable_key:
        raise AuthenticationError("Hosted login is unavailable.")
    try:
        response = httpx.get(
            url + "/auth/v1/user",
            headers={"Authorization": "Bearer " + credentials.credentials,
                     "apikey": settings.supabase_publishable_key},
            timeout=6,
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("email_confirmed_at") or data.get("is_anonymous"):
            raise AuthenticationError("Confirm your email before signing in.")
        return uuid.UUID(data["id"]), data["email"].strip().lower()
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AuthenticationError("Unable to verify this session.") from exc
