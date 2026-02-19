import hmac
import secrets

from flask import request, session

CSRF_SESSION_KEY = "_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


def generate_csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token() -> bool:
    expected = session.get(CSRF_SESSION_KEY)
    if not expected:
        return False

    provided = (
        request.headers.get(CSRF_HEADER_NAME)
        or request.form.get("csrf_token")
        or ""
    )
    if not provided:
        return False

    return hmac.compare_digest(expected, provided)
