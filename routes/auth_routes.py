from flask import (
    request,
    flash,
    jsonify,
    render_template,
    redirect,
    url_for
)
from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user
)
from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

from database.db import get_db_connection
from models.users import User
  # IMPORTANT: reuse same User class


def register_auth_routes(app):

    @app.route("/logout")
    def logout():
        logout_user()
        return redirect(url_for("login"))


    @app.route("/dashboard")
    @login_required
    def dashboard():
        return render_template("dashboard.html")


    @app.route("/api/current-user")
    @login_required
    def get_current_user():
        return jsonify({
            "id": current_user.id,
            "username": current_user.username
        })


    @app.route("/")
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username")
            password = request.form.get("password")

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, username, password_hash FROM users_login WHERE username = ?",
                username
            )
            row = cursor.fetchone()
            conn.close()

            if row and check_password_hash(row.password_hash, password):
                user = User(row.id, row.username)
                login_user(user)

                # 🔴 CLEAR PREVIOUS ACTIVE EXCEL FILES (VERY IMPORTANT)
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute(
                    """
                    UPDATE excel_files
                    SET is_active = 0
                    WHERE user_id = ?
                    """,
                    user.id
                )
                conn.commit()
                conn.close()

                return redirect(url_for("dashboard"))
            else:
                flash("Invalid username or password")

        return render_template("login.html")


    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if request.method == "POST":
            username = request.form.get("username")
            password = request.form.get("password")
            confirm_password = request.form.get("confirm_password")

            if password != confirm_password:
                flash("Passwords do not match")
                return render_template("signup.html")

            password_hash = generate_password_hash(password)

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT id FROM users_login WHERE username = ?",
                username
            )
            existing_user = cursor.fetchone()

            if existing_user:
                conn.close()
                flash("Username already exists")
                return render_template("signup.html")

            cursor.execute(
                "INSERT INTO users_login (username, password_hash) VALUES (?, ?)",
                username, password_hash
            )
            conn.commit()
            conn.close()

            flash("Signup successful. Please login.")
            return redirect(url_for("login"))

        return render_template("signup.html")
