from datetime import datetime

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from config import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    SECRET_KEY,
    SIMULATION_MODE,
    SQLALCHEMY_DATABASE_URI,
    SQLALCHEMY_TRACK_MODIFICATIONS,
)
from web.admin import admin_bp
from web.auth import auth_bp
from web.bluetooth_reader import (
    get_user_history,
    get_user_summary,
    get_training_plan,
    start_session_for_user,
    stop_session_for_user,
)
from web.extensions import db, login_manager
from web.models import User
from web.security import generate_csrf_token, validate_csrf_token
from web.state import get_session_state, read_state

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = SQLALCHEMY_DATABASE_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = SQLALCHEMY_TRACK_MODIFICATIONS

db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = "auth.login"
login_manager.login_message_category = "error"

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)

APP_VERSION = "4.0"


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": generate_csrf_token}


@app.before_request
def enforce_csrf():
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    if request.endpoint == "static":
        return None
    if validate_csrf_token():
        return None
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "message": "Invalid or missing CSRF token."}), 400
    return "Invalid or missing CSRF token.", 400


@login_manager.user_loader
def load_user(user_id: str):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def init_database() -> None:
    with app.app_context():
        db.create_all()
        _ensure_user_schema()


def _ensure_user_schema() -> None:
    inspector = inspect(db.engine)
    if "users" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("users")}
    changed = False

    if "is_verified" not in columns:
        db.session.execute(
            text("ALTER TABLE users ADD COLUMN is_verified BOOLEAN NOT NULL DEFAULT 0")
        )
        changed = True

    if "verified_at" not in columns:
        db.session.execute(text("ALTER TABLE users ADD COLUMN verified_at DATETIME"))
        changed = True

    if changed:
        db.session.commit()

    # Backfill indexes for older DBs that were created before model constraints.
    try:
        db.session.execute(
            text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_idx ON users (username)")
        )
        db.session.execute(
            text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_idx ON users (email)")
        )
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        print(f"[DB] Could not ensure unique indexes on users table: {exc}")


def seed_admin_account() -> None:
    with app.app_context():
        existing_admin = User.query.filter(
            (User.username == ADMIN_USERNAME) | (User.email == ADMIN_EMAIL)
        ).first()
        if existing_admin:
            changed = False
            if existing_admin.role != "admin":
                existing_admin.role = "admin"
                changed = True
            if not existing_admin.is_active_account:
                existing_admin.is_active_account = True
                changed = True
            if not existing_admin.is_verified:
                existing_admin.is_verified = True
                existing_admin.verified_at = existing_admin.verified_at or datetime.utcnow()
                changed = True
            if changed:
                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()
                    print(
                        "[AUTH] Existing admin update skipped due to conflicting unique fields."
                    )
            return

        admin = User(
            username=ADMIN_USERNAME,
            email=ADMIN_EMAIL,
            role="admin",
            is_active_account=True,
            is_verified=True,
            verified_at=datetime.utcnow(),
        )
        admin.set_password(ADMIN_PASSWORD)
        db.session.add(admin)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            print(
                "[AUTH] Admin seed skipped due to existing conflicting username/email. "
                "Review users table and .env admin credentials."
            )
            return
        print(
            f"[AUTH] Seeded admin account '{ADMIN_USERNAME}'. "
            f"Change ADMIN_PASSWORD in your .env (or OS env) in production."
        )


@app.route("/")
def landing():
    if current_user.is_authenticated:
        if getattr(current_user, "is_admin", False):
            return redirect(url_for("admin.admin_home"))
        return redirect(url_for("dashboard"))
    return render_template("landing.html")


@app.route("/dashboard")
@login_required
def dashboard():
    username = current_user.username or "User"
    display_name = username.split(".")[0].split("_")[0].split("-")[0].capitalize()
    avatar_initial = (display_name[:1] or "U").upper()
    return render_template(
        "dashboard.html",
        simulation_mode=SIMULATION_MODE,
        patient_id=f"PAT_U{current_user.id:06d}",
        version=APP_VERSION,
        display_name=display_name,
        avatar_initial=avatar_initial,
        user_email=current_user.email,
        username=username,
    )


@app.route("/profile")
@login_required
def profile():
    username = current_user.username or "User"
    display_name = username.split(".")[0].split("_")[0].split("-")[0].capitalize()
    avatar_initial = (display_name[:1] or "U").upper()
    if not current_user.is_active_account:
        account_status = "Disabled"
    else:
        account_status = "Verified" if current_user.is_verified else "Unverified"

    return render_template(
        "profile.html",
        version=APP_VERSION,
        username=username,
        display_name=display_name,
        avatar_initial=avatar_initial,
        user_email=current_user.email,
        account_status=account_status,
    )


@app.route("/training-plan")
@login_required
def training_plan():
    username = current_user.username or "User"
    display_name = username.split(".")[0].split("_")[0].split("-")[0].capitalize()
    avatar_initial = (display_name[:1] or "U").upper()
    return render_template(
        "training_plan.html",
        version=APP_VERSION,
        username=username,
        display_name=display_name,
        avatar_initial=avatar_initial,
        user_email=current_user.email,
    )


@app.route("/api/data")
@login_required
def data():
    state = read_state()
    summary = get_user_summary(current_user.username, user_id=current_user.id)
    training_plan_ctx = get_training_plan(current_user.username, user_id=current_user.id)
    session_ctx = get_session_state()
    owner_id = session_ctx.get("session_owner_id")
    owns_session = False
    try:
        owns_session = owner_id is not None and int(owner_id) == int(current_user.id)
    except (TypeError, ValueError):
        owns_session = False

    state["session_count"] = summary.get("total_sessions", 0)
    state["last_session"] = summary.get("last_session")
    state["recommendation"] = training_plan_ctx.get("recommendation") or {"max_angle": 0, "speed": 0}
    state["session_active"] = bool(session_ctx.get("session_active"))
    state["session_owner"] = (
        session_ctx.get("session_owner")
        if owns_session or bool(current_user.is_admin)
        else ("another user" if state["session_active"] else None)
    )
    state["session_owner_id"] = owner_id if (owns_session or bool(current_user.is_admin)) else None
    state["session_started_at"] = session_ctx.get("session_started_at")
    state["session_note"] = (
        session_ctx.get("session_note")
        if owns_session or bool(current_user.is_admin)
        else ("Session active for another user." if state["session_active"] else session_ctx.get("session_note"))
    )
    state["alert"] = state.get("alert") if (owns_session or bool(current_user.is_admin)) else None
    return jsonify(state)


@app.route("/data")
@login_required
def data_legacy():
    return data()


@app.route("/api/patient")
@login_required
def patient_summary():
    return jsonify(get_user_summary(current_user.username, user_id=current_user.id))


@app.route("/patient")
@login_required
def patient_summary_legacy():
    return patient_summary()


@app.route("/api/history")
@login_required
def session_history():
    raw_n = request.args.get("n", "10")
    try:
        n = int(raw_n)
        if n <= 0:
            raise ValueError("n must be positive")
    except ValueError:
        return jsonify({"error": "Query parameter 'n' must be a positive integer"}), 400

    n = min(n, 200)
    sessions = get_user_history(current_user.username, user_id=current_user.id, n=n)
    return jsonify(
        {
            "patient_id": f"PAT_U{current_user.id:06d}",
            "sessions": sessions,
            "count": len(sessions),
        }
    )


@app.route("/history")
@login_required
def session_history_legacy():
    return session_history()


@app.route("/api/training-plan")
@login_required
def training_plan_data():
    return jsonify(get_training_plan(current_user.username, user_id=current_user.id))


@app.post("/api/session/start")
@login_required
def start_session():
    ok, message = start_session_for_user(current_user.username, user_id=current_user.id)
    return jsonify({"ok": ok, "message": message}), (200 if ok else 409)


@app.post("/api/session/stop")
@login_required
def stop_session():
    ok, message = stop_session_for_user(
        current_user.username,
        is_admin=bool(current_user.is_admin),
        user_id=current_user.id,
    )
    return jsonify({"ok": ok, "message": message}), (200 if ok else 409)


@app.post("/api/profile/account")
@login_required
def update_account():
    payload = request.get_json(silent=True) or request.form
    new_username = (payload.get("username") or "").strip().lower()
    new_email = (payload.get("email") or "").strip().lower()

    if not new_username or not new_email:
        return jsonify({"ok": False, "message": "Username and email are required."}), 400

    session_ctx = get_session_state()
    owner_id = session_ctx.get("session_owner_id")
    try:
        if session_ctx.get("session_active") and owner_id is not None and int(owner_id) == int(current_user.id):
            return (
                jsonify(
                    {
                        "ok": False,
                        "message": "Stop your active session before changing username.",
                    }
                ),
                409,
            )
    except (TypeError, ValueError):
        pass

    existing_username = User.query.filter(User.username == new_username, User.id != current_user.id).first()
    if existing_username:
        return jsonify({"ok": False, "message": "Username already exists."}), 409

    existing_email = User.query.filter(User.email == new_email, User.id != current_user.id).first()
    if existing_email:
        return jsonify({"ok": False, "message": "Email already exists."}), 409

    current_user.username = new_username
    current_user.email = new_email
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"ok": False, "message": "Account update failed due to duplicate data."}), 409

    display_name = new_username.split(".")[0].split("_")[0].split("-")[0].capitalize()
    avatar_initial = (display_name[:1] or "U").upper()
    return jsonify(
        {
            "ok": True,
            "message": "Account details updated.",
            "username": current_user.username,
            "email": current_user.email,
            "display_name": display_name,
            "avatar_initial": avatar_initial,
        }
    )


@app.post("/api/profile/password")
@login_required
def update_password():
    payload = request.get_json(silent=True) or request.form
    current_password = payload.get("current_password", "")
    new_password = payload.get("new_password", "")
    confirm_password = payload.get("confirm_password", "")

    if not current_user.check_password(current_password):
        return jsonify({"ok": False, "message": "Current password is incorrect."}), 400

    if len(new_password) < 8:
        return jsonify({"ok": False, "message": "New password must be at least 8 characters."}), 400

    if new_password != confirm_password:
        return jsonify({"ok": False, "message": "Password confirmation does not match."}), 400

    current_user.set_password(new_password)
    db.session.commit()
    return jsonify({"ok": True, "message": "Password updated successfully."})


@app.post("/api/profile/verify")
@login_required
def verify_account():
    payload = request.get_json(silent=True) or request.form
    password = payload.get("password", "")
    if not current_user.check_password(password):
        return jsonify({"ok": False, "message": "Verification failed: incorrect password."}), 400
    current_user.is_verified = True
    current_user.verified_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"ok": True, "message": "Account verified successfully."})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "mode": "simulation" if SIMULATION_MODE else "hardware"})
