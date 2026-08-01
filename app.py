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
import json
import uuid
import requests
import cloudinary
import cloudinary.uploader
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
SITE_IMAGE_UPLOAD_DIR = os.path.join(FRONTEND_DIR, "assets", "images", "site_uploads")
ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp", "gif"}

os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
os.makedirs(GALLERY_UPLOAD_DIR, exist_ok=True)
os.makedirs(TEAM_UPLOAD_DIR, exist_ok=True)
os.makedirs(SITE_IMAGE_UPLOAD_DIR, exist_ok=True)

# ----------------------------------------------------------------------------
# Cloudinary: used to store admin-uploaded images (gallery / team / site
# photos) so they survive redeploys. Falls back to saving on local disk
# (old behaviour, NOT persistent on Render) if credentials aren't set.
# ----------------------------------------------------------------------------
CLOUDINARY_ENABLED = bool(os.environ.get("CLOUDINARY_URL", "").strip())
if CLOUDINARY_ENABLED:
    cloudinary.config(secure=True)  # reads CLOUDINARY_URL env var automatically


def upload_image_to_cloudinary(file_storage, folder):
    """Uploads a Flask file upload to Cloudinary and returns its public URL,
    or None if Cloudinary isn't configured."""
    if not CLOUDINARY_ENABLED:
        return None
    result = cloudinary.uploader.upload(
        file_storage,
        folder=f"ardhangini/{folder}",
        resource_type="image",
    )
    return result.get("secure_url")


app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "ardhangini-dev-secret-change-me")

# ----------------------------------------------------------------------------
# Database: use Render's free PostgreSQL (DATABASE_URL) when available, so
# data survives redeploys. Falls back to a local SQLite file for offline /
# local development when DATABASE_URL isn't set.
# ----------------------------------------------------------------------------
_database_url = os.environ.get("DATABASE_URL", "").strip()
if _database_url:
    # Render (and most providers) hand out URLs starting with "postgres://",
    # but SQLAlchemy's psycopg2 driver requires "postgresql://".
    if _database_url.startswith("postgres://"):
        _database_url = _database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = _database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "instance", "ardhangini.db")

app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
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
    """Every gallery photo — both the site's original built-in photos and the
    ones uploaded later through the admin panel — lives in this single table,
    so the owner can re-order, re-categorize, hide, or delete any of them
    from one place, and the change reflects immediately on the live site."""
    id = db.Column(db.Integer, primary_key=True)
    path = db.Column(db.String(255), nullable=False)       # relative to /frontend, e.g. assets/images/3.jpg
    filename = db.Column(db.String(255))                    # physical filename under gallery_uploads/ (uploads only, used for deletion)
    category = db.Column(db.String(30), default="decor")   # decor, mehendi, haldi, reception, candid
    alt_text = db.Column(db.String(255), default="")
    display_order = db.Column(db.Integer, default=0)        # lower shows first within a category
    is_builtin = db.Column(db.Boolean, default=False)        # True = one of the studio's original photos (file can't be deleted, only hidden)
    active = db.Column(db.Boolean, default=True)             # False = hidden from the live site, without deleting the file
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "src": self.path,
            "category": self.category,
            "alt": self.alt_text or "Ardhangini event photo",
            "order": self.display_order,
        }


class GalleryCategory(db.Model):
    """The filter tabs shown on the Gallery page (All/Decor/Mehendi/...) and
    the 'Category' dropdown in the admin upload form. The owner can add a
    new one, rename it, or delete it entirely from the admin panel."""
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(40), unique=True, nullable=False)   # stable id used in GalleryImage.category, never changes
    name = db.Column(db.String(60), nullable=False)                 # display label — this is what "rename" changes
    display_order = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {"slug": self.slug, "name": self.name, "order": self.display_order}


class Package(db.Model):
    """A pricing package (Basic / Premium / Ultra / any custom one the owner
    adds). Every visible detail — name, price, guest info, and the list of
    included/excluded features — is editable from the admin panel."""
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(80), nullable=False)
    subtitle = db.Column(db.String(200), default="")
    price = db.Column(db.String(40), default="")
    guest_info = db.Column(db.String(120), default="")
    badge = db.Column(db.String(60), default="")            # e.g. "Most Popular" — blank hides the ribbon
    cta_label = db.Column(db.String(60), default="Book This Package")
    highlighted = db.Column(db.Boolean, default=False)       # visually emphasized card, like the current "Premium"
    display_order = db.Column(db.Integer, default=0)
    features_json = db.Column(db.Text, default="[]")         # JSON list of {"text": "...", "included": true/false}

    def get_features(self):
        try:
            return json.loads(self.features_json or "[]")
        except (ValueError, TypeError):
            return []

    def set_features(self, features):
        self.features_json = json.dumps(features)

    def to_dict(self):
        return {
            "id": self.id,
            "key": self.key,
            "name": self.name,
            "subtitle": self.subtitle,
            "price": self.price,
            "guest_info": self.guest_info,
            "badge": self.badge,
            "cta_label": self.cta_label,
            "highlighted": self.highlighted,
            "order": self.display_order,
            "features": self.get_features(),
        }


class SiteImage(db.Model):
    """Named image 'slots' used across the site (hero collage photos, story
    section photos, etc.) so the owner can swap ANY of them from the admin
    panel without touching code — each slot falls back to its original
    default photo until the owner uploads a replacement."""
    key = db.Column(db.String(60), primary_key=True)
    path = db.Column(db.String(255), nullable=False)
    label = db.Column(db.String(150), default="")

    def to_dict(self):
        return {"key": self.key, "src": self.path, "label": self.label}


class ChatbotConfig(db.Model):
    """Settings for the website's AI chat widget (powered by Google Gemini).
    Only one row ever exists. The Gemini API key never leaves the server —
    it's used only for the server-to-Gemini call in api_chatbot_message()."""
    id = db.Column(db.Integer, primary_key=True)
    enabled = db.Column(db.Boolean, default=True)
    bot_name = db.Column(db.String(60), default="Ardhangini Assistant")
    bot_gender = db.Column(db.String(20), default="female")  # female / male / neutral
    gemini_api_key = db.Column(db.String(255), default="")
    welcome_message = db.Column(db.Text, default="Hi! I'm {name}. Ask me anything about Ardhangini — packages, pricing, gallery, or how to book.")

    @staticmethod
    def get_or_create():
        cfg = ChatbotConfig.query.first()
        if not cfg:
            cfg = ChatbotConfig(
                enabled=True, bot_name="Ardhangini Assistant", bot_gender="female", gemini_api_key="",
                welcome_message="Hi! I'm {name}. Ask me anything about Ardhangini — packages, pricing, gallery, or how to book.",
            )
            db.session.add(cfg)
            db.session.commit()
        return cfg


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


class Section(db.Model):
    """Dynamic, admin-creatable content sections. The owner can add a brand
    new section, rename it, edit its content, hide it, or delete it entirely
    from the admin panel — no code changes needed."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    slug = db.Column(db.String(150), unique=True, nullable=False)
    content = db.Column(db.Text, default="")   # HTML/rich text content
    display_order = db.Column(db.Integer, default=0)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "slug": self.slug,
            "content": self.content,
            "order": self.display_order,
            "active": self.active,
        }


DEFAULT_SETTINGS = {
    "phone_number": "+919002434104",
    "whatsapp_number": "919002434104",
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
    "cta_button_text": "Book a Consultation",
    "cta_button_url": "enquire.html",
}

# Seed list used only once, on first run, to populate the GalleryCategory
# table. After that, categories are fully managed from the admin panel.
GALLERY_CATEGORIES_SEED = ["Decor", "Mehendi", "Haldi", "Reception", "Candid"]

# The photos that originally shipped hardcoded inside assets/js/gallery.js.
# Seeded into the GalleryImage table once, on first run, so they become
# manageable (re-orderable, re-categorizable, hideable) from the admin panel
# too, just like uploaded photos.
BUILTIN_GALLERY_SEED = [
    ("assets/images/2.jpg",  "reception", "Elegant reception stage decor with drapes"),
    ("assets/images/3.jpg",  "decor",     "Marigold and rose floral mandap arrangement"),
    ("assets/images/4.jpg",  "mehendi",   "Mehendi ceremony seating with floral swing"),
    ("assets/images/5.jpg",  "decor",     "Grand entrance floral decor installation"),
    ("assets/images/6.jpg",  "haldi",     "Haldi ceremony yellow floral setup"),
    ("assets/images/7.jpg",  "reception", "Reception table centerpiece with candles"),
    ("assets/images/8.jpg",  "candid",    "Candid moment of the couple during ceremony"),
    ("assets/images/9.jpg",  "decor",     "Traditional mandap with drapery and lights"),
    ("assets/images/10.jpg", "mehendi",   "Mehendi decor with hanging marigold strings"),
    ("assets/images/11.jpg", "candid",    "Candid photography of wedding guests"),
    ("assets/images/12.jpg", "reception", "Evening reception decor with string lighting"),
    ("assets/images/13.jpg", "decor",     "Floral aisle decor leading to the mandap"),
    ("assets/images/14.jpg", "haldi",     "Haldi setup with yellow and marigold accents"),
    ("assets/images/15.jpg", "candid",    "Candid portrait during golden hour"),
    ("assets/images/16.jpg", "decor",     "Ornate stage backdrop with gold detailing"),
    ("assets/images/17.jpg", "mehendi",   "Mehendi function decor with cushions"),
    ("assets/images/18.jpg", "reception", "Reception hall wide shot with decor"),
    ("assets/images/19.jpg", "decor",     "Close-up of floral and drapery detailing"),
    ("assets/images/20.jpg", "candid",    "Candid laughter shared between families"),
]

# The three packages that originally shipped hardcoded inside pricing.html.
DEFAULT_PACKAGES = [
    dict(key="basic", name="Basic", subtitle="For intimate ceremonies & single-function events",
         price="30,000", guest_info="up to 100 guests", badge="", cta_label="Book This Package",
         highlighted=False, display_order=1, features=[
             {"text": "Single mandap or stage decor setup", "included": True},
             {"text": "12 hours of planning support", "included": True},
             {"text": "4 hours candid photography", "included": True},
             {"text": "Basic floral & drapery package", "included": True},
             {"text": "Mehendi/Haldi setup", "included": False},
             {"text": "Dedicated event manager", "included": False},
         ]),
    dict(key="premium", name="Premium", subtitle="For full multi-function weddings",
         price="80,000", guest_info="up to 300 guests", badge="Most Popular", cta_label="Book This Package",
         highlighted=True, display_order=2, features=[
             {"text": "Mandap + reception stage decor", "included": True},
             {"text": "Full planning across all functions", "included": True},
             {"text": "Full-day photography, 2 functions", "included": True},
             {"text": "Mehendi & Haldi courtyard styling", "included": True},
             {"text": "Dedicated on-site event manager", "included": True},
             {"text": "Drone & cinematic coverage", "included": False},
         ]),
    dict(key="ultra", name="Ultra", subtitle="For destination & grand-scale weddings",
         price="1,50,000", guest_info="300+ guests, multi-day", badge="", cta_label="Book This Package",
         highlighted=False, display_order=3, features=[
             {"text": "Bespoke decor across every function", "included": True},
             {"text": "End-to-end multi-day planning", "included": True},
             {"text": "Drone, cinematic & candid coverage", "included": True},
             {"text": "Guest travel & hospitality coordination", "included": True},
             {"text": "On-site team for the full event", "included": True},
             {"text": "Priority scheduling & concierge support", "included": True},
         ]),
]

# Named image slots used across the site (outside the gallery), and the
# default photo + human-readable label for each — shown in the admin
# "Site Images" page so the owner can swap any of them.
DEFAULT_SITE_IMAGES = [
    ("home_hero_1", "assets/images/8.jpg",  "Homepage — hero collage photo 1"),
    ("home_hero_2", "assets/images/5.jpg",  "Homepage — hero collage photo 2"),
    ("home_hero_3", "assets/images/9.jpg",  "Homepage — hero collage photo 3"),
    ("home_hero_4", "assets/images/16.jpg", "Homepage — hero collage photo 4"),
    ("home_hero_5", "assets/images/4.jpg",  "Homepage — hero collage photo 5"),
    ("home_hero_6", "assets/images/13.jpg", "Homepage — hero collage photo 6"),
    ("home_story",  "assets/images/3.jpg",  "Homepage — 'our story' section photo"),
    ("home_cta_bg", "assets/images/9.jpg",  "Homepage — call-to-action background photo"),
    ("about_story", "assets/images/13.jpg", "About page — 'how it began' photo"),
]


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
    """Returns every active gallery photo (built-in + admin-uploaded), in the
    exact order the owner has arranged in the admin panel."""
    images = (GalleryImage.query.filter_by(active=True)
              .order_by(GalleryImage.category.asc(), GalleryImage.display_order.asc(), GalleryImage.id.asc())
              .all())
    return jsonify([img.to_dict() for img in images])


@app.route("/api/gallery-categories", methods=["GET"])
def api_gallery_categories():
    """Returns the current filter-tab categories in order, for the Gallery
    page to build its tabs dynamically."""
    cats = GalleryCategory.query.order_by(GalleryCategory.display_order.asc(), GalleryCategory.id.asc()).all()
    return jsonify([c.to_dict() for c in cats])


@app.route("/api/packages", methods=["GET"])
def api_packages():
    packages = Package.query.order_by(Package.display_order.asc()).all()
    return jsonify([p.to_dict() for p in packages])


@app.route("/api/site-images", methods=["GET"])
def api_site_images():
    images = SiteImage.query.all()
    return jsonify({img.key: img.path for img in images})


# ----------------------------------------------------------------------------
# Chatbot — powered by Google Gemini. The API key is stored server-side only
# (set from the admin panel) and is never sent to the browser.
# ----------------------------------------------------------------------------
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_FALLBACK_MODEL = "gemini-2.5-flash-lite"
GEMINI_URL_TEMPLATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _chatbot_system_prompt(cfg):
    """Builds the instructions that keep the bot on-topic (Ardhangini / this
    website only), matching the visitor's language, and escalating genuine
    emergencies to WhatsApp."""
    settings = {k: SiteSetting.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
    packages = Package.query.order_by(Package.display_order.asc()).all()
    package_summary = "; ".join(
        f"{p.name} (₹{p.price} onward, {p.guest_info})" for p in packages
    ) or "no packages configured yet"

    pronoun = {"male": "he/him", "female": "she/her", "neutral": "they/them"}.get(cfg.bot_gender, "they/them")

    return f"""You are {cfg.bot_name}, the official chat assistant for Ardhangini, a wedding decor, planning, and photography studio. Your pronouns are {pronoun}.

STRICT SCOPE: Only answer questions about Ardhangini and this website — its services, wedding packages, pricing, gallery, booking process, contact details, business hours, and how to use the site. If someone asks about anything unrelated (general knowledge, other companies, coding help, personal advice unrelated to Ardhangini, etc.), politely decline and steer the conversation back to how you can help with Ardhangini or this website.

BUSINESS INFO YOU CAN SHARE:
- Address: {settings['address']}
- Phone: {settings['phone_number']}
- Email: {settings['email']}
- Business hours: {settings['business_hours']}
- Packages: {package_summary}
- To book: direct people to the Enquire page or ask them to share their event details, and a team member will follow up.

LANGUAGE: Always reply in the same language the visitor just wrote in (Bengali, English, Hinglish/Banglish, Hindi, or any other language) — match their language and script.

EMERGENCY / URGENT ISSUES: If the visitor describes an urgent problem you cannot resolve yourself — e.g. a booking emergency close to their event date, a payment issue, a serious complaint, or anything time-sensitive that needs a real person right now — tell them briefly that you're connecting them to the team on WhatsApp, and end your reply with this exact line on its own: ESCALATE:true
Otherwise, do not include that line at all.

Keep replies concise and warm, like a helpful wedding studio staff member texting a couple."""


def _call_gemini(cfg, system_prompt, history, user_message):
    contents = []
    for turn in history[-12:]:
        role = "model" if turn.get("role") == "assistant" else "user"
        text = str(turn.get("text", "")).strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": user_message}]})

    body = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 500},
    }

    def _try(model):
        resp = requests.post(
            GEMINI_URL_TEMPLATE.format(model=model),
            params={"key": cfg.gemini_api_key},
            json=body,
            timeout=20,
        )
        if not resp.ok:
            # Surface Google's actual error message (invalid key, model not found,
            # quota exceeded, etc.) instead of a bare status code.
            try:
                detail = resp.json().get("error", {}).get("message", resp.text)
            except ValueError:
                detail = resp.text
            raise RuntimeError(f"Gemini API error ({resp.status_code}) with model '{model}': {detail}")
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            block_reason = data.get("promptFeedback", {}).get("blockReason")
            raise RuntimeError(f"Gemini returned no candidates (blockReason={block_reason})")
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts).strip()

    try:
        return _try(GEMINI_MODEL)
    except RuntimeError as e:
        msg = str(e).lower()
        if "404" in msg or "not found" in msg or "429" in msg or "quota" in msg:
            # Model unavailable/renamed, or its quota is exhausted — retry once with the fallback model.
            return _try(GEMINI_FALLBACK_MODEL)
        raise


@app.route("/api/chatbot/config", methods=["GET"])
def api_chatbot_config():
    cfg = ChatbotConfig.get_or_create()
    return jsonify({
        "enabled": bool(cfg.enabled and cfg.gemini_api_key),
        "name": cfg.bot_name,
        "gender": cfg.bot_gender,
        "welcome_message": (cfg.welcome_message or "").replace("{name}", cfg.bot_name),
        "whatsapp_number": SiteSetting.get("whatsapp_number", DEFAULT_SETTINGS["whatsapp_number"]),
    })


@app.route("/api/chatbot/message", methods=["POST"])
def api_chatbot_message():
    cfg = ChatbotConfig.get_or_create()
    if not cfg.enabled:
        return jsonify({"ok": False, "error": "Chatbot is currently disabled."}), 503
    if not cfg.gemini_api_key:
        return jsonify({"ok": False, "error": "Chatbot isn't configured yet. Please add a Gemini API key in the admin panel."}), 503

    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    history = data.get("history") or []
    if not user_message:
        return jsonify({"ok": False, "error": "Empty message."}), 400
    if len(user_message) > 2000:
        user_message = user_message[:2000]

    system_prompt = _chatbot_system_prompt(cfg)
    try:
        reply = _call_gemini(cfg, system_prompt, history, user_message)
    except Exception as e:
        app.logger.error("Chatbot/Gemini call failed: %s", e)
        return jsonify({
            "ok": False,
            "error": "The assistant couldn't respond right now. Please try again, or contact us directly.",
        }), 502

    escalate = False
    if "ESCALATE:true" in reply:
        escalate = True
        reply = reply.replace("ESCALATE:true", "").strip()

    return jsonify({"ok": True, "reply": reply, "escalate": escalate})


@app.route("/api/team", methods=["GET"])
def api_team():
    members = TeamMember.query.order_by(TeamMember.display_order.asc(), TeamMember.id.asc()).all()
    return jsonify([m.to_dict() for m in members])


@app.route("/api/sections", methods=["GET"])
def api_sections():
    """Returns every active, admin-created section in display order, for the
    frontend to render dynamically."""
    sections = Section.query.filter_by(active=True).order_by(Section.display_order.asc(), Section.id.asc()).all()
    return jsonify([s.to_dict() for s in sections])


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
def _gallery_categories():
    return GalleryCategory.query.order_by(GalleryCategory.display_order.asc(), GalleryCategory.id.asc()).all()


def _gallery_category_slugs():
    return [c.slug for c in _gallery_categories()]


@app.route("/admin/gallery")
@login_required
def admin_gallery():
    images = (GalleryImage.query
              .order_by(GalleryImage.category.asc(), GalleryImage.display_order.asc(), GalleryImage.id.asc())
              .all())
    return render_template("admin/gallery.html", images=images, categories=_gallery_categories(), active="gallery")


@app.route("/admin/gallery/upload", methods=["POST"])
@login_required
def admin_gallery_upload():
    files = request.files.getlist("photos")
    category = request.form.get("category", "decor")
    alt_text = request.form.get("alt_text", "").strip()

    if category not in _gallery_category_slugs():
        category = _gallery_category_slugs()[0] if _gallery_category_slugs() else "decor"

    # New uploads go after whatever already has the highest order number in
    # that category, so they show up last until the owner re-orders them.
    max_order = db.session.query(db.func.max(GalleryImage.display_order)).filter_by(category=category).scalar() or 0

    uploaded = 0
    for file in files:
        if not file or file.filename == "":
            continue
        if not allowed_image(file.filename):
            flash(f"Skipped '{file.filename}' — only jpg, jpeg, png, webp, gif allowed.", "error")
            continue
        ext = file.filename.rsplit(".", 1)[1].lower()
        safe_name = f"{uuid.uuid4().hex}.{ext}"

        cloud_url = upload_image_to_cloudinary(file, "gallery")
        if cloud_url:
            image_path = cloud_url
            stored_filename = None  # nothing to delete locally later
        else:
            file.save(os.path.join(GALLERY_UPLOAD_DIR, safe_name))
            image_path = "assets/images/gallery_uploads/" + safe_name
            stored_filename = safe_name

        max_order += 1
        db.session.add(GalleryImage(
            filename=stored_filename,
            path=image_path,
            category=category, alt_text=alt_text,
            display_order=max_order, is_builtin=False, active=True,
        ))
        uploaded += 1

    if uploaded:
        db.session.commit()
        flash(f"{uploaded} photo(s) uploaded to the gallery.", "success")
    else:
        flash("No valid photos were uploaded.", "error")
    return redirect(url_for("admin_gallery"))


@app.route("/admin/gallery/<int:iid>/update", methods=["POST"])
@login_required
def admin_gallery_update(iid):
    image = db.get_or_404(GalleryImage, iid)
    category = request.form.get("category", image.category)
    if category in _gallery_category_slugs():
        image.category = category
    order = request.form.get("display_order", "").strip()
    if order.lstrip("-").isdigit():
        image.display_order = int(order)
    image.alt_text = request.form.get("alt_text", image.alt_text).strip()
    image.active = request.form.get("active") == "on"
    db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True, "message": "Photo updated."})
    flash("Photo updated.", "success")
    return redirect(url_for("admin_gallery"))


@app.route("/admin/gallery/<int:iid>/delete", methods=["POST"])
@login_required
def admin_gallery_delete(iid):
    image = db.get_or_404(GalleryImage, iid)
    if image.is_builtin:
        flash("Built-in studio photos can't be deleted — untick 'Show on site' to hide it instead.", "error")
        return redirect(url_for("admin_gallery"))
    if image.filename:
        filepath = os.path.join(GALLERY_UPLOAD_DIR, image.filename)
        if os.path.exists(filepath):
            os.remove(filepath)
    db.session.delete(image)
    db.session.commit()
    flash("Photo deleted.", "success")
    return redirect(url_for("admin_gallery"))


# ----------------------------------------------------------------------------
# Admin — gallery categories (the filter tabs: All/Decor/Mehendi/... — create
# new ones, rename them, or delete them from the admin panel)
# ----------------------------------------------------------------------------
@app.route("/admin/gallery-categories")
@login_required
def admin_gallery_categories():
    categories = _gallery_categories()
    # how many photos currently use each category, so the delete button can warn appropriately
    counts = {c.slug: GalleryImage.query.filter_by(category=c.slug).count() for c in categories}
    return render_template("admin/gallery_categories.html", categories=categories, counts=counts, active="gallery")


def _unique_category_slug(name):
    base = (name or "").strip().lower().replace(" ", "-") or f"category-{uuid.uuid4().hex[:6]}"
    slug = base
    if GalleryCategory.query.filter_by(slug=slug).first():
        slug = f"{base}-{uuid.uuid4().hex[:4]}"
    return slug


@app.route("/admin/gallery-categories/add", methods=["POST"])
@login_required
def admin_gallery_category_add():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Category name is required.", "error")
        return redirect(url_for("admin_gallery_categories"))

    max_order = db.session.query(db.func.max(GalleryCategory.display_order)).scalar() or 0
    db.session.add(GalleryCategory(
        slug=_unique_category_slug(name),
        name=name,
        display_order=max_order + 1,
    ))
    db.session.commit()
    flash(f"Category '{name}' created.", "success")
    return redirect(url_for("admin_gallery_categories"))


@app.route("/admin/gallery-categories/<int:cid>/update", methods=["POST"])
@login_required
def admin_gallery_category_update(cid):
    category = db.get_or_404(GalleryCategory, cid)
    new_name = request.form.get("name", category.name).strip()
    if not new_name:
        flash("Category name cannot be empty.", "error")
        return redirect(url_for("admin_gallery_categories"))
    category.name = new_name  # renaming only changes the display label; the slug (and linked photos) stay put
    order = request.form.get("display_order", "").strip()
    if order.lstrip("-").isdigit():
        category.display_order = int(order)
    db.session.commit()
    flash(f"Category renamed to '{category.name}'.", "success")
    return redirect(url_for("admin_gallery_categories"))


@app.route("/admin/gallery-categories/<int:cid>/delete", methods=["POST"])
@login_required
def admin_gallery_category_delete(cid):
    category = db.get_or_404(GalleryCategory, cid)
    photo_count = GalleryImage.query.filter_by(category=category.slug).count()
    if photo_count:
        flash(f"Can't delete '{category.name}' — {photo_count} photo(s) still use it. "
              f"Move them to another category first (Gallery Photos page).", "error")
        return redirect(url_for("admin_gallery_categories"))
    name = category.name
    db.session.delete(category)
    db.session.commit()
    flash(f"Category '{name}' deleted.", "success")
    return redirect(url_for("admin_gallery_categories"))


# ----------------------------------------------------------------------------
# Admin — pricing packages (Basic / Premium / Ultra / any custom ones added)
# ----------------------------------------------------------------------------
@app.route("/admin/pricing")
@login_required
def admin_pricing():
    packages = Package.query.order_by(Package.display_order.asc()).all()
    return render_template("admin/pricing.html", packages=packages, active="pricing")


def _features_from_form():
    """Reads the two textareas (one included feature per line, one excluded
    feature per line) posted by the pricing edit form into a features list."""
    included = [line.strip() for line in request.form.get("features_included", "").splitlines() if line.strip()]
    excluded = [line.strip() for line in request.form.get("features_excluded", "").splitlines() if line.strip()]
    return [{"text": t, "included": True} for t in included] + [{"text": t, "included": False} for t in excluded]


@app.route("/admin/pricing/<int:pid>/update", methods=["POST"])
@login_required
def admin_pricing_update(pid):
    package = db.get_or_404(Package, pid)
    package.name = request.form.get("name", package.name).strip()
    package.subtitle = request.form.get("subtitle", "").strip()
    package.price = request.form.get("price", "").strip()
    package.guest_info = request.form.get("guest_info", "").strip()
    package.badge = request.form.get("badge", "").strip()
    package.cta_label = request.form.get("cta_label", "Book This Package").strip() or "Book This Package"
    package.highlighted = request.form.get("highlighted") == "on"
    order = request.form.get("display_order", "").strip()
    if order.isdigit():
        package.display_order = int(order)
    package.set_features(_features_from_form())
    db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True, "message": f"'{package.name}' package updated."})
    flash(f"'{package.name}' package updated.", "success")
    return redirect(url_for("admin_pricing"))


@app.route("/admin/pricing/add", methods=["POST"])
@login_required
def admin_pricing_add():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Package name is required.", "error")
        return redirect(url_for("admin_pricing"))
    key = request.form.get("key", "").strip().lower().replace(" ", "-") or f"pkg-{uuid.uuid4().hex[:8]}"
    if Package.query.filter_by(key=key).first():
        key = f"{key}-{uuid.uuid4().hex[:4]}"
    max_order = db.session.query(db.func.max(Package.display_order)).scalar() or 0
    package = Package(
        key=key, name=name,
        subtitle=request.form.get("subtitle", "").strip(),
        price=request.form.get("price", "").strip(),
        guest_info=request.form.get("guest_info", "").strip(),
        badge=request.form.get("badge", "").strip(),
        cta_label=request.form.get("cta_label", "Book This Package").strip() or "Book This Package",
        highlighted=request.form.get("highlighted") == "on",
        display_order=max_order + 1,
    )
    package.set_features(_features_from_form())
    db.session.add(package)
    db.session.commit()
    flash(f"'{name}' package added.", "success")
    return redirect(url_for("admin_pricing"))


@app.route("/admin/pricing/<int:pid>/delete", methods=["POST"])
@login_required
def admin_pricing_delete(pid):
    package = db.get_or_404(Package, pid)
    db.session.delete(package)
    db.session.commit()
    flash("Package deleted.", "success")
    return redirect(url_for("admin_pricing"))


# ----------------------------------------------------------------------------
# Admin — site images (named photo slots used on the homepage & about page)
# ----------------------------------------------------------------------------
@app.route("/admin/images")
@login_required
def admin_images():
    images = SiteImage.query.order_by(SiteImage.key.asc()).all()
    images_dir = os.path.join(FRONTEND_DIR, "assets", "images")
    existing_files = sorted(
        [f for f in os.listdir(images_dir) if allowed_image(f) and f != "logo.png"]
    ) if os.path.isdir(images_dir) else []
    return render_template(
        "admin/images.html", images=images, active="images", existing_files=existing_files
    )


@app.route("/admin/images/<key>/set-existing", methods=["POST"])
@login_required
def admin_image_set_existing(key):
    """Point a site-image slot at a photo that already exists in
    frontend/assets/images (e.g. 1.jpg ... 20.jpg, bg.jpg) instead of
    uploading a new file."""
    image = db.session.get(SiteImage, key)
    if not image:
        abort(404)
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    filename = (request.form.get("filename") or "").strip()

    images_dir = os.path.join(FRONTEND_DIR, "assets", "images")
    safe_filename = os.path.basename(filename)
    full_path = os.path.join(images_dir, safe_filename)

    if not filename or not os.path.isfile(full_path):
        message = "Please choose a valid existing image."
        if is_ajax:
            return jsonify({"ok": False, "message": message}), 400
        flash(message, "error")
        return redirect(url_for("admin_images"))

    if image.path.startswith("assets/images/site_uploads/"):
        old_path = os.path.join(FRONTEND_DIR, image.path)
        if os.path.exists(old_path):
            os.remove(old_path)

    image.path = "assets/images/" + safe_filename
    db.session.commit()
    if is_ajax:
        return jsonify({"ok": True, "message": f"'{image.label}' updated.", "image_url": resolve_image_url(image.path)})
    flash(f"'{image.label}' updated.", "success")
    return redirect(url_for("admin_images"))


@app.route("/admin/images/<key>/update", methods=["POST"])
@login_required
def admin_image_update(key):
    image = db.session.get(SiteImage, key)
    if not image:
        abort(404)
    file = request.files.get("photo")
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if not file or file.filename == "" or not allowed_image(file.filename):
        if is_ajax:
            return jsonify({"ok": False, "message": "Please choose a photo (jpg, jpeg, png, webp or gif)."}), 400
        flash("Please choose a photo (jpg, jpeg, png, webp or gif).", "error")
        return redirect(url_for("admin_images"))
    ext = file.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"

    cloud_url = upload_image_to_cloudinary(file, "site")
    if cloud_url:
        new_path = cloud_url
    else:
        file.save(os.path.join(SITE_IMAGE_UPLOAD_DIR, safe_name))
        new_path = "assets/images/site_uploads/" + safe_name

    if image.path.startswith("assets/images/site_uploads/"):
        old_path = os.path.join(FRONTEND_DIR, image.path)
        if os.path.exists(old_path):
            os.remove(old_path)
    image.path = new_path
    db.session.commit()
    if is_ajax:
        return jsonify({"ok": True, "message": f"'{image.label}' updated.", "image_url": resolve_image_url(image.path)})
    flash(f"'{image.label}' updated.", "success")
    return redirect(url_for("admin_images"))


# ----------------------------------------------------------------------------
# Admin — chatbot settings (name, gender, enabled, Gemini API key)
# ----------------------------------------------------------------------------
@app.route("/admin/chatbot", methods=["GET", "POST"])
@login_required
def admin_chatbot():
    cfg = ChatbotConfig.get_or_create()
    if request.method == "POST":
        cfg.bot_name = request.form.get("bot_name", cfg.bot_name).strip() or cfg.bot_name
        gender = request.form.get("bot_gender", cfg.bot_gender)
        if gender in ("male", "female", "neutral"):
            cfg.bot_gender = gender
        cfg.enabled = request.form.get("enabled") == "on"
        cfg.welcome_message = request.form.get("welcome_message", cfg.welcome_message).strip() or cfg.welcome_message
        if request.form.get("clear_api_key") == "on":
            cfg.gemini_api_key = ""
        else:
            new_key = request.form.get("gemini_api_key", "").strip()
            if new_key:
                cfg.gemini_api_key = new_key
        db.session.commit()
        flash("Chatbot settings updated.", "success")
        return redirect(url_for("admin_chatbot"))
    return render_template("admin/chatbot.html", cfg=cfg, active="chatbot")


@app.route("/admin/chatbot/test", methods=["POST"])
@login_required
def admin_chatbot_test():
    cfg = ChatbotConfig.get_or_create()
    if not cfg.gemini_api_key:
        flash("Add a Gemini API key first, then test the connection.", "error")
        return redirect(url_for("admin_chatbot"))
    try:
        reply = _call_gemini(cfg, "You are a test assistant. Reply with exactly: Connection successful.", [], "Say hello")
        flash(f"✅ Connected to Gemini successfully. Sample reply: \"{reply[:150]}\"", "success")
    except Exception as e:
        flash(f"❌ Connection failed: {e}", "error")
    return redirect(url_for("admin_chatbot"))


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

    cloud_url = upload_image_to_cloudinary(file, "team")
    if cloud_url:
        photo_path = cloud_url
    else:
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
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    name = request.form.get("name", "").strip()
    title = request.form.get("title", "").strip()
    order = request.form.get("display_order", "0").strip()

    if not name or not title:
        if is_ajax:
            return jsonify({"ok": False, "message": "Name and title are required."}), 400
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

            cloud_url = upload_image_to_cloudinary(file, "team")
            if cloud_url:
                new_photo_path = cloud_url
            else:
                file.save(os.path.join(TEAM_UPLOAD_DIR, safe_name))
                new_photo_path = "assets/images/team_uploads/" + safe_name

            # remove old uploaded photo if it was one of ours (leave built-in defaults untouched)
            if member.photo.startswith("assets/images/team_uploads/"):
                old_path = os.path.join(FRONTEND_DIR, member.photo)
                if os.path.exists(old_path):
                    os.remove(old_path)
            member.photo = new_photo_path

    db.session.commit()
    if is_ajax:
        return jsonify({"ok": True, "message": "Team member updated.", "photo_url": resolve_image_url(member.photo)})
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
# Admin — dynamic sections (create / rename / edit / delete any custom
# section, entirely from the admin panel — no code changes needed)
# ----------------------------------------------------------------------------
@app.route("/admin/sections")
@login_required
def admin_sections():
    sections = Section.query.order_by(Section.display_order.asc(), Section.id.asc()).all()
    return render_template("admin/sections.html", sections=sections, active="sections")


def _unique_slug(title, existing_id=None):
    base = (title or "").strip().lower().replace(" ", "-") or f"section-{uuid.uuid4().hex[:6]}"
    slug = base
    query = Section.query.filter_by(slug=slug)
    if existing_id:
        query = query.filter(Section.id != existing_id)
    if query.first():
        slug = f"{base}-{uuid.uuid4().hex[:4]}"
    return slug


@app.route("/admin/sections/add", methods=["POST"])
@login_required
def admin_section_add():
    title = request.form.get("title", "").strip()
    if not title:
        flash("Section title is required.", "error")
        return redirect(url_for("admin_sections"))

    max_order = db.session.query(db.func.max(Section.display_order)).scalar() or 0
    section = Section(
        title=title,
        slug=_unique_slug(title),
        content=request.form.get("content", "").strip(),
        display_order=max_order + 1,
        active=True,
    )
    db.session.add(section)
    db.session.commit()
    flash(f"Section '{title}' created.", "success")
    return redirect(url_for("admin_sections"))


@app.route("/admin/sections/<int:sid>/update", methods=["POST"])
@login_required
def admin_section_update(sid):
    section = db.get_or_404(Section, sid)
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    new_title = request.form.get("title", section.title).strip()
    if not new_title:
        if is_ajax:
            return jsonify({"ok": False, "message": "Section title cannot be empty."}), 400
        flash("Section title cannot be empty.", "error")
        return redirect(url_for("admin_sections"))

    if new_title != section.title:
        section.slug = _unique_slug(new_title, existing_id=section.id)
    section.title = new_title
    section.content = request.form.get("content", section.content).strip()
    section.active = request.form.get("active") == "on"
    order = request.form.get("display_order", "").strip()
    if order.lstrip("-").isdigit():
        section.display_order = int(order)
    db.session.commit()
    if is_ajax:
        return jsonify({"ok": True, "message": f"Section '{section.title}' updated."})
    flash(f"Section '{section.title}' updated.", "success")
    return redirect(url_for("admin_sections"))


@app.route("/admin/sections/<int:sid>/delete", methods=["POST"])
@login_required
def admin_section_delete(sid):
    section = db.get_or_404(Section, sid)
    title = section.title
    db.session.delete(section)
    db.session.commit()
    flash(f"Section '{title}' deleted.", "success")
    return redirect(url_for("admin_sections"))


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


@app.template_global()
def resolve_image_url(path):
    """Used in admin templates: image paths are either a full Cloudinary
    URL (new uploads) or a path relative to /frontend (old/local uploads
    and built-in photos) — this returns the right <img src> for either."""
    if not path:
        return ""
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return url_for("frontend_files", filename=path)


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
    if GalleryCategory.query.count() == 0:
        for idx, name in enumerate(GALLERY_CATEGORIES_SEED, start=1):
            db.session.add(GalleryCategory(slug=name.lower(), name=name, display_order=idx))
    if GalleryImage.query.count() == 0:
        for idx, (path, category, alt) in enumerate(BUILTIN_GALLERY_SEED, start=1):
            db.session.add(GalleryImage(
                path=path, category=category, alt_text=alt,
                display_order=idx, is_builtin=True, active=True,
            ))
    if Package.query.count() == 0:
        for pkg in DEFAULT_PACKAGES:
            features = pkg.pop("features")
            p = Package(**pkg)
            p.set_features(features)
            db.session.add(p)
    if SiteImage.query.count() == 0:
        for key, path, label in DEFAULT_SITE_IMAGES:
            db.session.add(SiteImage(key=key, path=path, label=label))
    db.session.commit()
    ChatbotConfig.get_or_create()


def create_app():
    with app.app_context():
        _init_db()
    return app


# Ensure the database and default data exist whenever this module is imported,
# whether by "python run.py"/"python app.py" or by a production server like
# gunicorn (which imports app:app directly and never hits __main__ below).
with app.app_context():
    _init_db()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(debug=debug_mode, port=port, host="0.0.0.0")
