
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session
)
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from functools import wraps
from datetime import timedelta
import sqlite3
import os


# ==========================
# ENVIRONMENT
# ==========================

APP_ENV = os.environ.get("APP_ENV", "development").lower()
IS_PRODUCTION = APP_ENV == "production"

SECRET_KEY = os.environ.get("SECRET_KEY")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
DATABASE_URL = os.environ.get("DATABASE_URL")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY belum diatur!")

if not ADMIN_PASSWORD:
    raise RuntimeError("ADMIN_PASSWORD belum diatur!")

if IS_PRODUCTION and len(SECRET_KEY) < 32:
    raise RuntimeError("SECRET_KEY production minimal 32 karakter!")

# Normalisasi URL PostgreSQL
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://", "postgresql://", 1
    )


# ==========================
# APP CONFIGURATION
# ==========================

app = Flask(__name__)

app.config.update(
    SECRET_KEY=SECRET_KEY,
    DEBUG=False,

    SESSION_COOKIE_NAME="dafa_admin_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=IS_PRODUCTION,

    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    SESSION_REFRESH_EACH_REQUEST=True,

    MAX_CONTENT_LENGTH=2 * 1024 * 1024
)

ADMIN_PASSWORD_HASH = generate_password_hash(ADMIN_PASSWORD)

DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database.db"
)


# ==========================
# DATABASE CONNECTION
# ==========================

class DatabaseConnection:

    def __init__(self, connection, is_postgres=False):
        self.connection = connection
        self.is_postgres = is_postgres

    def execute(self, query, params=()):
        if self.is_postgres:
            query = query.replace("?", "%s")

        return self.connection.execute(query, params)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db_connection():

    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row

        connection = psycopg.connect(
            DATABASE_URL,
            row_factory=dict_row,
            connect_timeout=10
        )

        return DatabaseConnection(
            connection,
            is_postgres=True
        )

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    return DatabaseConnection(connection)


# ==========================
# DATABASE INITIALIZATION
# ==========================

def init_db():

    connection = get_db_connection()

    if DATABASE_URL:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id BIGSERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(254) NOT NULL,
                message VARCHAR(2000) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

    else:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

    connection.commit()
    connection.close()


# Inisialisasi juga ketika dijalankan melalui Gunicorn
init_db()


# ==========================
# SECURITY
# ==========================

csrf = CSRFProtect(app)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=os.environ.get(
        "RATELIMIT_STORAGE_URI",
        "memory://"
    )
)


# ==========================
# LOGIN PROTECTION
# ==========================

def login_required(route):

    @wraps(route)
    def wrapper(*args, **kwargs):

        if not session.get("admin_logged_in"):
            session.clear()
            return redirect(url_for("login"))

        return route(*args, **kwargs)

    return wrapper


# ==========================
# HOME / CONTACT
# ==========================

@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        message = request.form.get("message", "").strip()

        if not name or not email or not message:
            flash("Semua kolom wajib diisi.", "error")

        elif (
            len(name) > 100
            or len(email) > 254
            or len(message) > 2000
        ):
            flash("Data terlalu panjang.", "error")

        elif "@" not in email or "." not in email.split("@")[-1]:
            flash("Format email tidak valid.", "error")

        else:
            connection = get_db_connection()

            try:
                connection.execute(
                    """
                    INSERT INTO messages (name, email, message)
                    VALUES (?, ?, ?)
                    """,
                    (name, email, message)
                )

                connection.commit()
                flash("Pesan berhasil disimpan!", "success")

            finally:
                connection.close()

        return redirect(url_for("home") + "#contact")

    return render_template("index.html")


# ==========================
# ADMIN LOGIN
# ==========================

@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():

    if session.get("admin_logged_in"):
        return redirect(url_for("messages"))

    if request.method == "POST":

        password = request.form.get("password", "")

        if check_password_hash(ADMIN_PASSWORD_HASH, password):

            session.clear()
            session.permanent = True
            session["admin_logged_in"] = True

            return redirect(url_for("messages"))

        flash("Password salah.", "error")

    return render_template("login.html")


# ==========================
# ADMIN DASHBOARD
# ==========================

@app.route("/messages")
@login_required
def messages():

    search = request.args.get("q", "").strip()
    sort = request.args.get("sort", "newest")

    if sort not in ("newest", "oldest"):
        sort = "newest"

    try:
        page = max(1, int(request.args.get("page", 1)))
    except (ValueError, TypeError):
        page = 1

    per_page = 5
    offset = (page - 1) * per_page
    order = "DESC" if sort == "newest" else "ASC"

    connection = get_db_connection()

    try:
        if search:
            search_value = f"%{search}%"

            total = connection.execute(
                """
                SELECT COUNT(*) AS count FROM messages
                WHERE name LIKE ?
                   OR email LIKE ?
                   OR message LIKE ?
                """,
                (search_value, search_value, search_value)
            ).fetchone()["count"]

            data = connection.execute(
                f"""
                SELECT * FROM messages
                WHERE name LIKE ?
                   OR email LIKE ?
                   OR message LIKE ?
                ORDER BY id {order}
                LIMIT ? OFFSET ?
                """,
                (
                    search_value,
                    search_value,
                    search_value,
                    per_page,
                    offset
                )
            ).fetchall()

        else:
            total = connection.execute(
                "SELECT COUNT(*) AS count FROM messages"
            ).fetchone()["count"]

            data = connection.execute(
                f"""
                SELECT * FROM messages
                ORDER BY id {order}
                LIMIT ? OFFSET ?
                """,
                (per_page, offset)
            ).fetchall()

    finally:
        connection.close()

    total_pages = max(1, (total + per_page - 1) // per_page)

    if page > total_pages:
        return redirect(
            url_for(
                "messages",
                q=search,
                sort=sort,
                page=total_pages
            )
        )

    return render_template(
        "messages.html",
        messages=data,
        search=search,
        sort=sort,
        page=page,
        total_pages=total_pages,
        total=total
    )


# ==========================
# EDIT MESSAGE
# ==========================

@app.route("/edit/<int:message_id>", methods=["GET", "POST"])
@login_required
def edit_message(message_id):

    connection = get_db_connection()

    try:
        message = connection.execute(
            "SELECT * FROM messages WHERE id = ?",
            (message_id,)
        ).fetchone()

        if message is None:
            flash("Pesan tidak ditemukan.", "error")
            return redirect(url_for("messages"))

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            content = request.form.get("message", "").strip()

            if not name or not email or not content:
                flash("Semua kolom wajib diisi.", "error")

            elif (
                len(name) > 100
                or len(email) > 254
                or len(content) > 2000
            ):
                flash("Data terlalu panjang.", "error")

            elif "@" not in email or "." not in email.split("@")[-1]:
                flash("Format email tidak valid.", "error")

            else:
                connection.execute(
                    """
                    UPDATE messages
                    SET name = ?, email = ?, message = ?
                    WHERE id = ?
                    """,
                    (name, email, content, message_id)
                )

                connection.commit()

                flash("Pesan berhasil diperbarui.", "success")
                return redirect(url_for("messages"))

    finally:
        connection.close()

    return render_template(
        "edit_message.html",
        message=message
    )


# ==========================
# DELETE MESSAGE
# ==========================

@app.route("/delete/<int:message_id>", methods=["POST"])
@login_required
def delete_message(message_id):

    connection = get_db_connection()

    try:
        cursor = connection.execute(
            "DELETE FROM messages WHERE id = ?",
            (message_id,)
        )

        connection.commit()
        deleted = cursor.rowcount

    finally:
        connection.close()

    if deleted:
        flash("Pesan berhasil dihapus.", "success")
    else:
        flash("Pesan tidak ditemukan.", "error")

    return redirect(url_for("messages"))


# ==========================
# LOGOUT
# ==========================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    session.clear()

    flash("Kamu berhasil logout.", "success")

    return redirect(url_for("login"))


# ==========================
# ERROR HANDLERS
# ==========================

@app.errorhandler(429)
def ratelimit_handler(error):

    return (
        "Terlalu banyak percobaan login. "
        "Silakan tunggu satu menit sebelum mencoba lagi.",
        429
    )


@app.errorhandler(400)
def handle_bad_request(error):

    return (
        "Permintaan tidak valid. "
        "Periksa token CSRF dan coba lagi.",
        400
    )


@app.errorhandler(404)
def page_not_found(error):

    return render_template("404.html"), 404


# ==========================
# RUN SERVER
# ==========================

if __name__ == "__main__":

    if IS_PRODUCTION:
        raise RuntimeError(
            "Jalankan production menggunakan WSGI server, "
            "bukan app.run()."
        )

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
