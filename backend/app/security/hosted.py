"""Hosted accounts use the configured project's authenticated user endpoint."""
import hashlib
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from fastapi import Request

from app.config import get_settings
from app.security.auth import Credentials
from app.security.rate_limit import token_limiter
from app.security.refusals import client_address
from app.utils.errors import AuthenticationError, ServiceUnavailableError


@dataclass(frozen=True)
class HostedIdentity:
    user_id: uuid.UUID
    email: str
    session_id: uuid.UUID
    has_second_factor: bool = False  # an authenticator app is connected with the account
    used_second_factor: bool = False  # and its code was typed for this login


# A page sends several requests at once. The answer for one token is reused for a short time,
# so not every request waits for the login service. Our own database is still asked every time,
# so a login that was ended here or a blocked account is refused at once.
CACHE_SECONDS = 60
_cache: dict[str, tuple[float, HostedIdentity]] = {}
_cache_lock = threading.Lock()


def _remember(key: str, identity: HostedIdentity, expires_at: float | None) -> None:
    """Never longer than the token itself is valid."""
    seconds = CACHE_SECONDS if expires_at is None else min(CACHE_SECONDS, expires_at - time.time())
    now = time.monotonic()
    with _cache_lock:
        for old in [name for name, (until, _) in _cache.items() if until < now]:
            del _cache[old]
        _cache[key] = (now + seconds, identity)


def _claims(token: str) -> dict[str, Any]:
    """Unconfirmed until the login service has accepted the token. That is why the signature is not checked here."""
    try:
        return jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        return {}


def _session_id(claims: dict[str, Any], token_hash: str) -> uuid.UUID:
    """The same for every refreshed token of one login. Without this claim each token counts as its own login."""
    try:
        return uuid.UUID(str(claims["session_id"]))
    except (KeyError, ValueError):
        return uuid.uuid5(uuid.NAMESPACE_URL, token_hash)


def forget_identities() -> None:
    with _cache_lock:
        _cache.clear()


def _manage_account(method: str, user_id: uuid.UUID, path: str = "") -> httpx.Response:
    """One call with the service key. Something that is already gone (404) is fine."""
    settings = get_settings()
    key = settings.supabase_service_key.get_secret_value()
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):  # only the older keys are also accepted as a token
        headers["Authorization"] = "Bearer " + key
    try:
        response = httpx.request(
            method, f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{user_id}{path}",
            headers=headers, timeout=10,
        )
        if response.status_code != 404:
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ServiceUnavailableError("The login service did not answer. Nothing was deleted. Try again later.") from exc
    return response


def delete_login(user_id: uuid.UUID) -> None:
    """Remove the login account at Supabase, so no name or e-mail stays there."""
    _manage_account("DELETE", user_id)
    forget_identities()


def remove_second_factors(user_id: uuid.UUID) -> int:
    """For somebody who lost the phone. Returns how many apps were connected."""
    response = _manage_account("GET", user_id, "/factors")
    factors = response.json() if response.status_code == 200 else []
    for factor in factors:
        _manage_account("DELETE", user_id, f"/factors/{uuid.UUID(str(factor['id']))}")
    forget_identities()
    return len(factors)


def verified_identity(credentials: Credentials, request: Request) -> HostedIdentity:
    settings = get_settings()
    url = settings.supabase_url.rstrip("/")
    if not credentials or not url.startswith("https://") or not settings.supabase_publishable_key:
        raise AuthenticationError("Hosted login is unavailable.")
    cache_key = hashlib.sha256(credentials.credentials.encode()).hexdigest()
    with _cache_lock:
        cached = _cache.get(cache_key)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    claims = _claims(credentials.credentials)
    if claims.get("exp", time.time() + 1) <= time.time():  # the login service would refuse it anyway
        raise AuthenticationError("Your login is missing or has expired. Please log in again.")
    token_limiter.check(client_address(request))  # invented tokens must not keep the login service busy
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
        identity = HostedIdentity(
            uuid.UUID(data["id"]), data["email"].strip().lower(), _session_id(claims, cache_key),
            has_second_factor=any(factor.get("status") == "verified" for factor in data.get("factors") or []),
            used_second_factor=claims.get("aal") == "aal2",  # genuine: the login service accepted this token
        )
        _remember(cache_key, identity, claims.get("exp"))
        return identity
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AuthenticationError("Unable to verify this session.") from exc
