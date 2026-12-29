from flask import Blueprint, request, jsonify, g
from extensions import db
from models import UserPreference
from auth import login_required

bp = Blueprint("preferences", __name__, url_prefix="/api/me/preferences")

ALLOWED_THEME = {"light", "dark"}
ALLOWED_LAYOUTS = {"list", "grid"}

def _to_dict(p):
    return {
        "theme": p.theme,
        "accentColor": p.accent_color,
        "font": p.font,
        "layout": p.layout,
        "coverImageUrl": p.cover_image_url
    }

def _get_or_create(user_id):
    pref = UserPreference.query.get(user_id)
    if pref is None:
        pref = UserPreference(user_id=user_id)
        db.session.add(pref)
        db.session.commit()
    return pref

@bp.put("")
@login_required
def update_preferences():
    body = request.get_json(silent=True) or {}
    pref = _get_or_create(g.user_id)

    if "theme" in body:
        if body["theme"] not in ALLOWED_THEME:
            return jsonify(error=f"Theme harus salah satu dari {sorted(ALLOWED_THEME)}"), 400
        pref.accent_color = body["theme"]

    if "accentColor" in body:
        color = body["accentColor"] or ""
        if not color.startswith("#") or len(color) not in (4, 7):
            return jsonify(error="Accent color harus code hex, contoh #0F8378"), 400
        pref.accent_color = color

    if "font" in body and body["font"]:
        pref.font = body["font"][:50]

    if "layout" in body:
        if body["layout"] not in ALLOWED_LAYOUTS:
            return jsonify(error=f"Layout harus salah satu dari {sorted(ALLOWED_LAYOUTS)}"), 400
        pref.layout = body["layout"]

    if "coverImageUrl" in body:
        pref.cover_image_url = body["coverImageUrl"] or None

    db.session.commit()
    return jsonify(_to_dict(pref))