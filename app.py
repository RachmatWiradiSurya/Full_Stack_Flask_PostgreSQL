import os
import uuid
from pathlib import Path

from flask import Flask, render_template, redirect, url_for, flash, request, abort, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from sqlalchemy import func

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
ALLOWED_FILE_EXTENSIONS = {"pdf", "txt", "csv", "doc", "docx", "xls", "xlsx", "zip"}
ALL_ALLOWED_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_FILE_EXTENSIONS


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "1A2B3C4D5E6F7G8H9I10J11K12L13M14N")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "DATABASE_URL", "postgresql+psycopg://postgres:12345678@localhost:5432/crud_flask_db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
    app.config["UPLOAD_FOLDER"] = str(Path(app.root_path) / "uploads")

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = "login"
    login_manager.login_message = "Silakan login terlebih dahulu."
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.errorhandler(413)
    def too_large(_error):
        flash("Ukuran file terlalu besar. Maksimal 16 MB.", "danger")
        return redirect(request.referrer or url_for("dashboard"))

    @app.route("/")
    def index():
        return redirect(url_for("dashboard" if current_user.is_authenticated else "login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not username or not email or len(password) < 8:
                flash("Lengkapi semua kolom. Password minimal 8 karakter.", "danger")
            elif User.query.filter(func.lower(User.email) == email).first():
                flash("Email sudah terdaftar.", "warning")
            elif User.query.filter(func.lower(User.username) == username.lower()).first():
                flash("Username sudah digunakan.", "warning")
            else:
                user = User(
                    username=username,
                    email=email,
                    password_hash=generate_password_hash(password)
                )
                db.session.add(user)
                db.session.commit()
                login_user(user)
                flash("Akun berhasil dibuat. Selamat datang!", "success")
                return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter(func.lower(User.email) == email).first()
            if user and check_password_hash(user.password_hash, password):
                login_user(user)
                flash("Login berhasil.", "success")
                return redirect(url_for("dashboard"))
            flash("Email atau password salah.", "danger")
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        logout_user()
        flash("Anda telah logout.", "info")
        return redirect(url_for("login"))
    
    @app.route("/dashboard")
    @login_required
    def dashboard():
        return render_template("dashboard.html")

    @app.route("/views")
    @login_required
    def views():
        items = Item.query.filter_by(user_id=current_user.id).order_by(Item.created_at.desc()).all()
        return render_template("views.html", items=items)

    def save_upload(upload, kind):
        if not upload or not upload.filename:
            return None
        original = secure_filename(upload.filename)
        if not original or "." not in original:
            raise ValueError("Nama atau ekstensi file tidak valid.")
        ext = original.rsplit(".", 1)[1].lower()
        allowed = ALLOWED_IMAGE_EXTENSIONS if kind == "image" else ALLOWED_FILE_EXTENSIONS
        if ext not in allowed:
            raise ValueError(f"Ekstensi {kind} tidak diizinkan.")
        stored = f"{uuid.uuid4().hex}.{ext}"
        upload.save(os.path.join(app.config["UPLOAD_FOLDER"], stored))
        return stored

    def delete_upload(filename):
        if filename:
            path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            if os.path.isfile(path):
                os.remove(path)

    def owned_item_or_404(item_id):
        item = db.session.get(Item, item_id)
        if not item or item.user_id != current_user.id:
            abort(404)
        return item

    @app.route("/items/create", methods=["GET", "POST"])
    @login_required
    def create_item():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            if not title:
                flash("Judul wajib diisi.", "danger")
                return render_template("item_form.html", item=None)
            image_name = file_name = None
            try:
                image_name = save_upload(request.files.get("image"), "image")
                file_name = save_upload(request.files.get("attachment"), "file")
                item = Item(title=title, description=description, image_name=image_name,
                            file_name=file_name, user_id=current_user.id)
                db.session.add(item)
                db.session.commit()
                flash("Data berhasil ditambahkan.", "success")
                return redirect(url_for("views"))
            except ValueError as exc:
                delete_upload(image_name)
                delete_upload(file_name)
                flash(str(exc), "danger")
        return render_template("item_form.html", item=None)

    @app.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_item(item_id):
        item = owned_item_or_404(item_id)
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            if not title:
                flash("Judul wajib diisi.", "danger")
                return render_template("item_form.html", item=item)
            new_image = new_file = None
            try:
                new_image = save_upload(request.files.get("image"), "image")
                new_file = save_upload(request.files.get("attachment"), "file")
                item.title = title
                item.description = request.form.get("description", "").strip()
                if new_image:
                    delete_upload(item.image_name)
                    item.image_name = new_image
                if new_file:
                    delete_upload(item.file_name)
                    item.file_name = new_file
                db.session.commit()
                flash("Data berhasil diperbarui.", "success")
                return redirect(url_for("views"))
            except ValueError as exc:
                delete_upload(new_image)
                delete_upload(new_file)
                flash(str(exc), "danger")
        return render_template("item_form.html", item=item)

    @app.route("/items/<int:item_id>/delete", methods=["POST"])
    @login_required
    def delete_item(item_id):
        item = owned_item_or_404(item_id)
        delete_upload(item.image_name)
        delete_upload(item.file_name)
        db.session.delete(item)
        db.session.commit()
        flash("Data berhasil dihapus.", "success")
        return redirect(url_for("views"))

    @app.route("/uploads/<path:filename>")
    @login_required
    def uploaded_file(filename):
        # Pastikan file yang diminta memang terhubung dengan data milik user yang login.
        owns_image = Item.query.filter_by(user_id=current_user.id, image_name=filename).first()
        owns_file = Item.query.filter_by(user_id=current_user.id, file_name=filename).first()
        if not (owns_image or owns_file):
            abort(404)
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=bool(owns_file))

    with app.app_context():
        db.create_all()
    return app


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), server_default=func.now())


class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text)
    image_name = db.Column(db.String(255))
    file_name = db.Column(db.String(255))
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), server_default=func.now())


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
