import jwt
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Blueprint, request, jsonify, g, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db
from models import User, UserPreference

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

_DUMMY_HASH = generate_password_hash("DummyKu123")

def _issue_token(user_id):
    # token response
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(seconds=current_app.config["JWT_EXPIRES_SECONDS"])
    }
    token = jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")
    return token, current_app.config["JWT_EXPIRES_SECONDS"]

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(error="Token tidak ada"), 401
        try:
            payload = jwt.decode(header[7:], current_app.config["SECRET_KEY"], algorithms=["HS256"])
        except jwt.PyJWTError:
            return jsonify(error="Token tidak valid"), 401
        g.user_id = int(payload["sub"])
        return fn(*args, **kwargs)
    return wrapper 

@bp.post("/register")
def register():
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""

    if not name or not email or len(password) < 8:
        return jsonify(error="Nama, email, dan password (minimal 8 karakter) wajib diisi"), 400
    if len(password.encode()) > 72:
        return jsonify(error="Password terlalu panjang"), 400
    if User.query.filter_by(email=email).first() is not None:
        return jsonify(error="Email sudah terdaftar"), 409

    user = User(email=email, password_hash=generate_password_hash(password), name=name)
    db.session.add(user)
    db.session.flush()
    db.session.add(UserPreference(user_id=user.id))
    db.session.commit()
    return jsonify(id=user.id, email=user.email, name=user.name), 201
    

@bp.post("/login")
def login():
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""

    user = User.query.filter_by(email=email).first()

    hash_to_check = user.password_hash if user else _DUMMY_HASH
    valid = check_password_hash(hash_to_check, password)

    if user is None or not valid:
        return jsonify(error="Email atau password salah"), 401

    token, expires_in = _issue_token(user.id)
    return jsonify(accessToken=token, tokenType="Bearer", expiresIn=expires_in)
    
        