"""Authentication and landing routes for EDUPREDICT."""

from functools import wraps
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from config import PROJECT_INFO
from database.db import get_user_by_username

auth_bp = Blueprint("auth", __name__)


def login_required(role: str = None):
    """Decorator protecting pages and API routes by session login and optional role."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user = session.get("user")
            if not user:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required."}), 401
                return redirect(url_for("auth.login"))
            if role and user.get("role") != role:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Insufficient permissions for this resource."}), 403
                if user.get("role") == "teacher":
                    return redirect(url_for("teacher.dashboard"))
                return redirect(url_for("student.dashboard"))
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


@auth_bp.route("/")
def index():
    """Render the EduPredict landing page."""
    return render_template("landing.html", project=PROJECT_INFO)


@auth_bp.route("/portals")
def portals():
    """Render the separate portal selection page (Student Login vs Teacher Login)."""
    return render_template("portal_select.html", project=PROJECT_INFO)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Render login page and authenticate Student or Teacher/Admin accounts."""
    if request.method == "GET":
        user = session.get("user")
        if user:
            if user.get("role") == "teacher":
                return redirect(url_for("teacher.dashboard"))
            return redirect(url_for("student.dashboard"))
        preselected_role = request.args.get("role", "student").strip().lower()
        if preselected_role not in {"student", "teacher"}:
            preselected_role = "student"
        return render_template(
            "login.html",
            project=PROJECT_INFO,
            preselected_role=preselected_role,
        )

    data = request.get_json(silent=True) if request.is_json else request.form
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    selected_role = str(data.get("role", "")).strip().lower()

    if not username or not password:
        msg = "Please enter both username and password."
        if request.is_json:
            return jsonify({"error": msg}), 400
        return render_template("login.html", project=PROJECT_INFO, error=msg)

    user = get_user_by_username(username)
    if not user or not check_password_hash(user["password_hash"], password):
        msg = "Invalid username or password."
        if request.is_json:
            return jsonify({"error": msg}), 401
        return render_template("login.html", project=PROJECT_INFO, error=msg)

    if selected_role and selected_role in {"student", "teacher"} and user["role"] != selected_role:
        msg = f"Account '{username}' is registered as a {user['role'].title()}, not {selected_role.title()}."
        if request.is_json:
            return jsonify({"error": msg}), 403
        return render_template("login.html", project=PROJECT_INFO, error=msg)

    session["user"] = {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "full_name": user["full_name"],
        "linked_student_id": user["linked_student_id"],
    }

    target = url_for("teacher.dashboard") if user["role"] == "teacher" else url_for("student.dashboard")
    if request.is_json:
        return jsonify({"success": True, "redirect": target, "user": session["user"]})
    return redirect(target)


@auth_bp.route("/logout")
def logout():
    """Sign out and return to login screen."""
    session.clear()
    return redirect(url_for("auth.login"))
