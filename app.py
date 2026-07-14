"""
Ardhangini — Unified Backend (serves frontend + admin panel + API, all on ONE port)
Run:
    pip install -r requirements.txt
    python run.py
Then open http://localhost:5000  (website)  and  http://localhost:5000/admin  (admin panel)
Default admin login: admin@ardhangini.in / admin123
"""
import os
import csv
import io
import uuid
from datetime import datetime
from functools import wraps

from flask import (
    Flask, request, jsonify, session, render_template, redirect, url_for,
    flash, send_from_directory, abort, Response
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_cors import CORS

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
GALLERY_UPLOAD_DIR = os.path.join(FRONTEND_DIR, "assets", "images", "gallery_uploads")
TEAM_UPLOAD_DIR = os.path.join(FRONTEND_DIR, "assets", "images", "team_uploads")
ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp", "gif"}

os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
os.makedirs(GALLERY_UPLOAD_DIR, exist_ok=True)
os.makedirs(TEAM_UPLOAD_DIR, exist_ok=True)

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "ardhangini-dev-secret-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "instance", "ardhangini.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB upload limit

db = SQLAlchemy(app)
CORS(app)


# ----------------------------------------------------------------------------
# Models
# ----------------------------------------------------------------------------
class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)


class Enquiry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(20), default="enquire")
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120))
    city = db.Column(db.String(80))
    event_date = db.Column(db.String(20))
    package = db.Column(db.String(40))
    requirement_type = db.Column(db.String(40))
    services = db.Column(db.String(255))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default="New")
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SiteSetting(db.Model):
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.Text, default="")

    @staticmethod
    def get(key, default=""):
        row = db.session.get(SiteSetting, key)
        return row.value if row else default

    @staticmethod
    def set(key, value):
        row = db.session.get(SiteSetting, key)
        if row:
            row.value = value
        else:
            db.session.add(SiteSetting(key=key, value=value))


class GalleryImage(db.Model):
    """Photos uploaded through the admin panel — shown alongside the site's built-in gallery photos."""
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)   # stored under frontend/assets/images/gallery_uploads/
    category = db.Column(db.String(30), default="decor")   # decor, mehendi, haldi, reception, candid
    alt_text = db.Column(db.String(255), default="")
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "src": "assets/images/gallery_uploads/" + self.filename,
            "category": self.category,
            "alt": self.alt_text or "Ardhangini event photo",
        }


class TeamMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    photo = db.Column(db.String(255), nullable=False)  # path relative to /frontend, e.g. assets/images/team_uploads/xxx.jpg
    display_order = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "title": self.title,
            "src": self.photo,
            "order": self.display_order,
        }


DEFAULT_SETTINGS = {
    "phone_number": "+91 98000 00000",
    "whatsapp_number": "919800000000",
    "email": "hello@ardhangini.in",
    "address": "42 Camac Street, Kolkata, West Bengal 700016, India",
    "business_hours": "Mon – Sat: 10 AM – 7 PM",
    "instagram_url": "https://instagram.com/ardhangini",
    "facebook_url": "https://facebook.com/ardhangini",
    "pinterest_url": "https://pinterest.com/ardhangini",
    "site_tagline": "Weddings, Reimagined",
    "hero_heading": "Every ritual, beautifully held.",
    "basic_price": "1,25,000",
    "premium_price": "2,75,000",
    "ultra_price": "4,95,000",
}

GALLERY_CATEGORIES = ["decor", "mehendi", "haldi", "reception", "candid"]


# ----------------------------------------------------------------------------
# Auth helpers
# ----------------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper


def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXT


# ----------------------------------------------------------------------------
# Public API
# ----------------------------------------------------------------------------
@app.route("/api/enquiries", methods=["POST"])
def api_create_enquiry():
    data = request.get_json(silent=True) or request.form
    if not data.get("name") or not data.get("phone"):
        return jsonify({"ok": False, "error": "Name and phone are required."}), 400

    services = data.get("services")
    if isinstance(services, list):
        services = ", ".join(services)

    enquiry = Enquiry(
        source=data.get("source", "enquire"),
        name=data.get("name", "").strip(),
        phone=data.get("phone", "").strip(),
        email=data.get("email", "").strip(),
        city=data.get("city", "").strip(),
        event_date=data.get("event_date", "").strip(),
        package=data.get("package", "").strip(),
        requirement_type=data.get("requirement_type", "").strip(),
        services=services or "",
        message=data.get("requirements") or data.get("message") or "",
    )
    db.session.add(enquiry)
    db.session.commit()
    return jsonify({"ok": True, "id": enquiry.id}), 201


@app.route("/api/settings", methods=["GET"])
def api_settings():
    result = {k: SiteSetting.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
    return jsonify(result)


@app.route("/api/gallery", methods=["GET"])
def api_gallery():
    """Returns only the admin-uploaded photos. The frontend merges these with
    its built-in static gallery array (assets/js/gallery.js)."""
    images = GalleryImage.query.order_by(GalleryImage.uploaded_at.desc()).all()
    return jsonify([img.to_dict() for img in images])


@app.route("/api/team", methods=["GET"])
def api_team():
    members = TeamMember.query.order_by(TeamMember.display_order.asc(), TeamMember.id.asc()).all()
    return jsonify([m.to_dict() for m in members])


# ----------------------------------------------------------------------------
# Admin — auth
# ----------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = AdminUser.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session["admin_id"] = user.id
            session["admin_email"] = user.email
            return redirect(url_for("admin_dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


# ----------------------------------------------------------------------------
# Admin — dashboard
# ----------------------------------------------------------------------------
@app.route("/admin")
@app.route("/admin/dashboard")
@login_required
def admin_dashboard():
    total = Enquiry.query.count()
    new_count = Enquiry.query.filter_by(status="New").count()
    contacted_count = Enquiry.query.filter_by(status="Contacted").count()
    converted_count = Enquiry.query.filter_by(status="Converted").count()
    recent = Enquiry.query.order_by(Enquiry.created_at.desc()).limit(6).all()
    gallery_count = GalleryImage.query.count()
    return render_template(
        "admin/dashboard.html",
        total=total, new_count=new_count, contacted_count=contacted_count,
        converted_count=converted_count, recent=recent, gallery_count=gallery_count, active="dashboard",
    )


# ----------------------------------------------------------------------------
# Admin — enquiry tracking
# ----------------------------------------------------------------------------
@app.route("/admin/enquiries")
@login_required
def admin_enquiries():
    status_filter = request.args.get("status", "")
    source_filter = request.args.get("source", "")
    q = request.args.get("q", "")

    query = Enquiry.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    if source_filter:
        query = query.filter_by(source=source_filter)
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Enquiry.name.ilike(like), Enquiry.phone.ilike(like), Enquiry.email.ilike(like)))

    enquiries = query.order_by(Enquiry.created_at.desc()).all()
    return render_template("admin/enquiries.html", enquiries=enquiries,
                            status_filter=status_filter, source_filter=source_filter, q=q, active="enquiries")


@app.route("/admin/enquiries/<int:eid>/update", methods=["POST"])
@login_required
def admin_enquiry_update(eid):
    enquiry = db.get_or_404(Enquiry, eid)
    enquiry.status = request.form.get("status", enquiry.status)
    enquiry.notes = request.form.get("notes", enquiry.notes)
    db.session.commit()
    flash("Enquiry updated.", "success")
    return redirect(url_for("admin_enquiries"))


@app.route("/admin/enquiries/<int:eid>/delete", methods=["POST"])
@login_required
def admin_enquiry_delete(eid):
    enquiry = db.get_or_404(Enquiry, eid)
    db.session.delete(enquiry)
    db.session.commit()
    flash("Enquiry deleted.", "success")
    return redirect(url_for("admin_enquiries"))


@app.route("/admin/enquiries/export")
@login_required
def admin_enquiries_export():
    """Export enquiries to CSV, respecting the same filters as the list page."""
    status_filter = request.args.get("status", "")
    source_filter = request.args.get("source", "")
    q = request.args.get("q", "")

    query = Enquiry.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    if source_filter:
        query = query.filter_by(source=source_filter)
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Enquiry.name.ilike(like), Enquiry.phone.ilike(like), Enquiry.email.ilike(like)))

    enquiries = query.order_by(Enquiry.created_at.desc()).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "ID", "Name", "Phone", "Email", "City", "Event Date", "Package",
        "Requirement Type", "Services", "Message", "Status", "Notes", "Source", "Received At",
    ])
    for e in enquiries:
        writer.writerow([
            e.id, e.name, e.phone, e.email, e.city, e.event_date, e.package,
            e.requirement_type, e.services, e.message, e.status, e.notes, e.source,
            e.created_at.strftime("%Y-%m-%d %H:%M") if e.created_at else "",
        ])

    filename = f"ardhangini-enquiries-{datetime.utcnow().strftime('%Y%m%d-%H%M')}.csv"
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ----------------------------------------------------------------------------
# Admin — site settings
# ----------------------------------------------------------------------------
@app.route("/admin/settings", methods=["GET", "POST"])
@login_required
def admin_settings():
    if request.method == "POST":
        for key in DEFAULT_SETTINGS.keys():
            SiteSetting.set(key, request.form.get(key, "").strip())
        db.session.commit()
        flash("Site settings updated. Changes reflect on the live site immediately.", "success")
        return redirect(url_for("admin_settings"))

    settings = {k: SiteSetting.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
    return render_template("admin/settings.html", settings=settings, active="settings")


# ----------------------------------------------------------------------------
# Admin — gallery (upload / delete photos)
# ----------------------------------------------------------------------------
@app.route("/admin/gallery")
@login_required
def admin_gallery():
    images = GalleryImage.query.order_by(GalleryImage.uploaded_at.desc()).all()
    return render_template("admin/gallery.html", images=images, categories=GALLERY_CATEGORIES, active="gallery")


@app.route("/admin/gallery/upload", methods=["POST"])
@login_required
def admin_gallery_upload():
    files = request.files.getlist("photos")
    category = request.form.get("category", "decor")
    alt_text = request.form.get("alt_text", "").strip()

    if category not in GALLERY_CATEGORIES:
        category = "decor"

    uploaded = 0
    for file in files:
        if not file or file.filename == "":
            continue
        if not allowed_image(file.filename):
            flash(f"Skipped '{file.filename}' — only jpg, jpeg, png, webp, gif allowed.", "error")
            continue
        ext = file.filename.rsplit(".", 1)[1].lower()
        safe_name = f"{uuid.uuid4().hex}.{ext}"
        file.save(os.path.join(GALLERY_UPLOAD_DIR, safe_name))
        db.session.add(GalleryImage(filename=safe_name, category=category, alt_text=alt_text))
        uploaded += 1

    if uploaded:
        db.session.commit()
        flash(f"{uploaded} photo(s) uploaded to the gallery.", "success")
    else:
        flash("No valid photos were uploaded.", "error")
    return redirect(url_for("admin_gallery"))


@app.route("/admin/gallery/<int:iid>/delete", methods=["POST"])
@login_required
def admin_gallery_delete(iid):
    image = db.get_or_404(GalleryImage, iid)
    filepath = os.path.join(GALLERY_UPLOAD_DIR, image.filename)
    if os.path.exists(filepath):
        os.remove(filepath)
    db.session.delete(image)
    db.session.commit()
    flash("Photo deleted.", "success")
    return redirect(url_for("admin_gallery"))


# ----------------------------------------------------------------------------
# Admin — team members ("The People Behind Ardhangini" on the About page)
# ----------------------------------------------------------------------------
@app.route("/admin/team")
@login_required
def admin_team():
    members = TeamMember.query.order_by(TeamMember.display_order.asc(), TeamMember.id.asc()).all()
    return render_template("admin/team.html", members=members, active="team")


@app.route("/admin/team/add", methods=["POST"])
@login_required
def admin_team_add():
    name = request.form.get("name", "").strip()
    title = request.form.get("title", "").strip()
    order = request.form.get("display_order", "0").strip()
    file = request.files.get("photo")

    if not name or not title:
        flash("Name and title are required.", "error")
        return redirect(url_for("admin_team"))
    if not file or file.filename == "" or not allowed_image(file.filename):
        flash("Please choose a photo (jpg, jpeg, png, webp or gif).", "error")
        return redirect(url_for("admin_team"))

    ext = file.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(TEAM_UPLOAD_DIR, safe_name))
    photo_path = "assets/images/team_uploads/" + safe_name

    db.session.add(TeamMember(
        name=name, title=title, photo=photo_path,
        display_order=int(order) if order.isdigit() else 0,
    ))
    db.session.commit()
    flash("Team member added.", "success")
    return redirect(url_for("admin_team"))


@app.route("/admin/team/<int:mid>/update", methods=["POST"])
@login_required
def admin_team_update(mid):
    member = db.get_or_404(TeamMember, mid)
    name = request.form.get("name", "").strip()
    title = request.form.get("title", "").strip()
    order = request.form.get("display_order", "0").strip()

    if not name or not title:
        flash("Name and title are required.", "error")
        return redirect(url_for("admin_team"))

    member.name = name
    member.title = title
    member.display_order = int(order) if order.isdigit() else member.display_order

    file = request.files.get("photo")
    if file and file.filename != "":
        if not allowed_image(file.filename):
            flash("Photo skipped — only jpg, jpeg, png, webp or gif allowed.", "error")
        else:
            ext = file.filename.rsplit(".", 1)[1].lower()
            safe_name = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(TEAM_UPLOAD_DIR, safe_name))
            # remove old uploaded photo if it was one of ours (leave built-in defaults untouched)
            if member.photo.startswith("assets/images/team_uploads/"):
                old_path = os.path.join(FRONTEND_DIR, member.photo)
                if os.path.exists(old_path):
                    os.remove(old_path)
            member.photo = "assets/images/team_uploads/" + safe_name

    db.session.commit()
    flash("Team member updated.", "success")
    return redirect(url_for("admin_team"))


@app.route("/admin/team/<int:mid>/delete", methods=["POST"])
@login_required
def admin_team_delete(mid):
    member = db.get_or_404(TeamMember, mid)
    if member.photo.startswith("assets/images/team_uploads/"):
        filepath = os.path.join(FRONTEND_DIR, member.photo)
        if os.path.exists(filepath):
            os.remove(filepath)
    db.session.delete(member)
    db.session.commit()
    flash("Team member removed.", "success")
    return redirect(url_for("admin_team"))


# ----------------------------------------------------------------------------
# Admin — account
# ----------------------------------------------------------------------------
@app.route("/admin/account", methods=["GET", "POST"])
@login_required
def admin_account():
    user = db.session.get(AdminUser, session["admin_id"])
    if request.method == "POST":
        form_type = request.form.get("form_type", "password")

        if form_type == "email":
            new_email = request.form.get("new_email", "").strip().lower()
            current_pw = request.form.get("current_password_email", "")
            if not user.check_password(current_pw):
                flash("Current password is incorrect.", "error")
            elif not new_email or "@" not in new_email:
                flash("Please enter a valid email address.", "error")
            elif AdminUser.query.filter(AdminUser.email == new_email, AdminUser.id != user.id).first():
                flash("That email is already in use.", "error")
            else:
                user.email = new_email
                session["admin_email"] = new_email
                db.session.commit()
                flash("Email address updated.", "success")
            return redirect(url_for("admin_account"))

        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")
        if not user.check_password(current_pw):
            flash("Current password is incorrect.", "error")
        elif len(new_pw) < 6:
            flash("New password must be at least 6 characters.", "error")
        elif new_pw != confirm_pw:
            flash("New password and confirmation do not match.", "error")
        else:
            user.set_password(new_pw)
            db.session.commit()
            flash("Password changed successfully.", "success")
        return redirect(url_for("admin_account"))
    return render_template("admin/account.html", user=user, active="account")


# ----------------------------------------------------------------------------
# Frontend — serve the static website (index.html, contact.html, assets/...)
# This is what lets ONE Flask server run the whole thing on ONE port.
# ----------------------------------------------------------------------------
@app.route("/")
def frontend_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:filename>")
def frontend_files(filename):
    full_path = os.path.join(FRONTEND_DIR, filename)
    if not os.path.isfile(full_path):
        abort(404)
    return send_from_directory(FRONTEND_DIR, filename)


# ----------------------------------------------------------------------------
# CLI / bootstrap
# ----------------------------------------------------------------------------
@app.cli.command("init-db")
def init_db_cmd():
    _init_db()
    print("Database initialised.")


def _init_db():
    db.create_all()
    if not AdminUser.query.filter_by(email="admin@ardhangini.in").first():
        u = AdminUser(email="admin@ardhangini.in")
        u.set_password("admin123")
        db.session.add(u)
    for k, v in DEFAULT_SETTINGS.items():
        if not db.session.get(SiteSetting, k):
            db.session.add(SiteSetting(key=k, value=v))
    if TeamMember.query.count() == 0:
        db.session.add_all([
            TeamMember(name="Ananya Sen", title="Founder & Creative Director", photo="assets/images/8.jpg", display_order=1),
            TeamMember(name="Rohit Basak", title="Head of Planning", photo="assets/images/11.jpg", display_order=2),
            TeamMember(name="Meera Dutta", title="Lead Photographer", photo="assets/images/15.jpg", display_order=3),
        ])
    db.session.commit()


def create_app():
    with app.app_context():
        _init_db()
    return app


# Ensure the database and default data exist whenever this module is imported,
# whether by "python run.py" or by a production server like gunicorn.
with app.app_context():
    _init_db()


if __name__ == "__main__":
    create_app()
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=debug_mode, port=port, host="0.0.0.0")
