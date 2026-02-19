from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from web.decorators import admin_required
from web.extensions import db
from web.models import User

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _active_admin_count() -> int:
    return User.query.filter_by(role="admin", is_active_account=True).count()


@admin_bp.route("/")
@login_required
@admin_required
def admin_home():
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active_account=True).count()
    admins = User.query.filter_by(role="admin").count()
    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        active_users=active_users,
        admins=admins,
    )


@admin_bp.route("/users")
@login_required
@admin_required
def admin_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin_users.html", users=users)


@admin_bp.route("/users/create", methods=["POST"])
@login_required
@admin_required
def create_user():
    username = request.form.get("username", "").strip().lower()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "user").strip().lower()

    if not username or not email or not password:
        flash("Username, email, and password are required.", "error")
        return redirect(url_for("admin.admin_users"))
    if len(password) < 8:
        flash("Password must be at least 8 characters.", "error")
        return redirect(url_for("admin.admin_users"))
    if role not in {"admin", "user"}:
        flash("Invalid role selected.", "error")
        return redirect(url_for("admin.admin_users"))

    existing = User.query.filter((User.username == username) | (User.email == email)).first()
    if existing:
        flash("A user with that username or email already exists.", "error")
        return redirect(url_for("admin.admin_users"))

    user = User(
        username=username,
        email=email,
        role=role,
        is_active_account=True,
        is_verified=False,
    )
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("A user with that username or email already exists.", "error")
        return redirect(url_for("admin.admin_users"))
    flash(f"User '{username}' created successfully.", "success")
    return redirect(url_for("admin.admin_users"))


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@login_required
@admin_required
def toggle_user_active(user_id: int):
    user = User.query.get_or_404(user_id)
    activate = request.form.get("activate") == "1"

    if user.id == current_user.id and not activate:
        flash("You cannot disable your own account.", "error")
        return redirect(url_for("admin.admin_users"))

    if user.role == "admin" and not activate and _active_admin_count() <= 1:
        flash("Cannot disable the last active admin account.", "error")
        return redirect(url_for("admin.admin_users"))

    user.is_active_account = activate
    db.session.commit()
    flash(f"User '{user.username}' updated.", "success")
    return redirect(url_for("admin.admin_users"))


@admin_bp.route("/users/<int:user_id>/set-role", methods=["POST"])
@login_required
@admin_required
def set_user_role(user_id: int):
    user = User.query.get_or_404(user_id)
    role = request.form.get("role", "").strip().lower()

    if role not in {"admin", "user"}:
        flash("Invalid role selected.", "error")
        return redirect(url_for("admin.admin_users"))

    if user.role == "admin" and role != "admin":
        if user.id == current_user.id:
            flash("You cannot remove your own admin role.", "error")
            return redirect(url_for("admin.admin_users"))
        if _active_admin_count() <= 1 and user.is_active_account:
            flash("Cannot remove the role of the last active admin account.", "error")
            return redirect(url_for("admin.admin_users"))

    user.role = role
    db.session.commit()
    flash(f"Role for '{user.username}' updated to {role}.", "success")
    return redirect(url_for("admin.admin_users"))


@admin_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@login_required
@admin_required
def reset_user_password(user_id: int):
    user = User.query.get_or_404(user_id)
    new_password = request.form.get("new_password", "")

    if len(new_password) < 8:
        flash("Password must be at least 8 characters.", "error")
        return redirect(url_for("admin.admin_users"))

    user.set_password(new_password)
    db.session.commit()
    flash(f"Password reset for '{user.username}'.", "success")
    return redirect(url_for("admin.admin_users"))
