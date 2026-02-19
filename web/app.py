from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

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
from web.extensions import db, login_manager
from web.models import User
from web.state import read_state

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

APP_VERSION = "3.0"
_patient_ref = None


@login_manager.user_loader
def load_user(user_id: str):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def set_patient(patient):
    global _patient_ref
    _patient_ref = patient


def init_database() -> None:
    with app.app_context():
        db.create_all()


def seed_admin_account() -> None:
    with app.app_context():
        existing_admin = User.query.filter_by(username=ADMIN_USERNAME).first()
        if existing_admin:
            return

        admin = User(
            username=ADMIN_USERNAME,
            email=ADMIN_EMAIL,
            role="admin",
            is_active_account=True,
        )
        admin.set_password(ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()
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
    return render_template(
        "dashboard.html",
        simulation_mode=SIMULATION_MODE,
        patient_id=_patient_ref.patient_id if _patient_ref else "-",
        version=APP_VERSION,
    )


@app.route("/api/data")
@login_required
def data():
    return jsonify(read_state())


@app.route("/data")
@login_required
def data_legacy():
    return jsonify(read_state())


@app.route("/api/patient")
@login_required
def patient_summary():
    if _patient_ref is None:
        return jsonify({"error": "Patient not initialized"}), 503
    return jsonify(_patient_ref.summary())


@app.route("/patient")
@login_required
def patient_summary_legacy():
    if _patient_ref is None:
        return jsonify({"error": "Patient not initialized"}), 503
    return jsonify(_patient_ref.summary())


@app.route("/api/history")
@login_required
def session_history():
    if _patient_ref is None:
        return jsonify({"error": "Patient not initialized"}), 503

    raw_n = request.args.get("n", "10")
    try:
        n = int(raw_n)
        if n <= 0:
            raise ValueError("n must be positive")
    except ValueError:
        return jsonify({"error": "Query parameter 'n' must be a positive integer"}), 400

    n = min(n, 200)
    sessions = _patient_ref.get_recent_sessions(n)
    return jsonify(
        {
            "patient_id": _patient_ref.patient_id,
            "sessions": sessions,
            "count": len(sessions),
        }
    )


@app.route("/history")
@login_required
def session_history_legacy():
    return session_history()


@app.route("/health")
def health():
    return jsonify(
        {"status": "ok", "mode": "simulation" if SIMULATION_MODE else "hardware"}
    )
