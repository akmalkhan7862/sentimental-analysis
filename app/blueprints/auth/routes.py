from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.user import User
from app.utils.validators import (
    InputValidationError,
    validate_email,
    validate_full_name,
    validate_password,
)

auth_bp = Blueprint("auth", __name__)


def _is_safe_next_url(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html", email=email), 401

        if not user.is_active:
            flash("This account has been deactivated.", "danger")
            return render_template("auth/login.html", email=email), 403

        login_user(user, remember=remember)
        next_url = request.args.get("next") or request.form.get("next")
        if _is_safe_next_url(next_url):
            return redirect(next_url)
        return redirect(url_for("dashboard.overview"))

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))

    form_data = {"full_name": "", "email": ""}
    if request.method == "POST":
        form_data["full_name"] = request.form.get("full_name") or ""
        form_data["email"] = request.form.get("email") or ""
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        try:
            full_name = validate_full_name(form_data["full_name"])
            email = validate_email(form_data["email"])
            validated_password = validate_password(password)
            if validated_password != confirm_password:
                raise InputValidationError("Passwords do not match.", field="confirm_password")
        except InputValidationError as exc:
            flash(exc.message, "danger")
            return render_template("auth/register.html", **form_data), 400

        if User.query.filter_by(email=email).first() is not None:
            flash("An account with this email address already exists.", "danger")
            return render_template("auth/register.html", **form_data), 409

        user = User(full_name=full_name, email=email)
        user.set_password(validated_password)
        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("An account with this email address already exists.", "danger")
            return render_template("auth/register.html", **form_data), 409

        login_user(user)
        flash("Account created successfully.", "success")
        return redirect(url_for("dashboard.overview"))

    return render_template("auth/register.html", **form_data)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
