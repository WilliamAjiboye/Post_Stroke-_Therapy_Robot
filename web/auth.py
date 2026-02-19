import threading
import time
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from web.models import User

auth_bp = Blueprint("auth", __name__)

_auth_lock = threading.Lock()
_failed_logins = {}
_WINDOW_SECONDS = 10 * 60
_MAX_ATTEMPTS = 6
_LOCK_SECONDS = 15 * 60


def _is_safe_redirect(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and parsed.path.startswith("/")


def _auth_key(email: str) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.remote_addr or "unknown")
    return f"{ip}|{email}"


def _check_rate_limit(key: str) -> tuple[bool, int]:
    now = int(time.time())
    with _auth_lock:
        record = _failed_logins.get(key, {"attempts": [], "locked_until": 0})
        record["attempts"] = [ts for ts in record["attempts"] if now - ts <= _WINDOW_SECONDS]

        if record["locked_until"] > now:
            _failed_logins[key] = record
            return True, int(record["locked_until"] - now)

        if len(record["attempts"]) >= _MAX_ATTEMPTS:
            record["locked_until"] = now + _LOCK_SECONDS
            record["attempts"] = []
            _failed_logins[key] = record
            return True, _LOCK_SECONDS

        _failed_logins[key] = record
        return False, 0


def _register_failed_attempt(key: str) -> None:
    now = int(time.time())
    with _auth_lock:
        record = _failed_logins.get(key, {"attempts": [], "locked_until": 0})
        record["attempts"] = [ts for ts in record["attempts"] if now - ts <= _WINDOW_SECONDS]
        record["attempts"].append(now)
        _failed_logins[key] = record


def _clear_failed_attempts(key: str) -> None:
    with _auth_lock:
        _failed_logins.pop(key, None)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if getattr(current_user, "is_admin", False):
            return redirect(url_for("admin.admin_home"))
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        auth_key = _auth_key(email)

        limited, wait_seconds = _check_rate_limit(auth_key)
        if limited:
            wait_minutes = max(1, wait_seconds // 60)
            flash(
                f"Too many login attempts. Try again in about {wait_minutes} minute(s).",
                "error",
            )
            return render_template("login.html"), 429

        user = User.query.filter(User.email == email).first()

        if user is None or not user.check_password(password):
            _register_failed_attempt(auth_key)
            flash("Invalid email or password.", "error")
            return render_template("login.html"), 401

        if not user.is_active_account:
            flash("This account has been disabled. Contact an administrator.", "error")
            return render_template("login.html"), 403

        _clear_failed_attempts(auth_key)
        login_user(user)
        next_url = request.args.get("next")
        if _is_safe_redirect(next_url):
            return redirect(next_url)
        if user.is_admin:
            return redirect(url_for("admin.admin_home"))
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
