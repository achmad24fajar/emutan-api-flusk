import secrets
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, g
from extensions import db
from models import Note, ShareLink
from auth import login_required

bp = Blueprint("shares", __name__, url_prefix="/api")

def _to_dict(link):
    return {
        "id": link.id,
        "token": link.token,
        "url": f"/s/{link.token}",
        "expiresAt": link.expires_at.isoformat() if link.expires_at else None,
        "createdAt": link.created_at.isoformat()
    }

def _find_owned_note(note_id):
    return Note.query.filter_by(id=note_id, owner_id=g.user_id).first()

@bp.get("/notes/<int:note_id>/share-links")
@login_required
def list_share_links(note_id):
    note = _find_owned_note(note_id)
    if note is None:
        return jsonify(error="Catatan tidak ditemukan"), 404

    now = datetime.now(timezone.utc)
    links = [l for l in note.share_links if l.is_active(now)]
    return jsonify([_to_dict(l) for l in links])

@bp.post("/notes/<int:note_id>/share-links")
@login_required
def create_share_link(note_id):
    note = _find_owned_note(note_id)
    if note is None:
        return jsonify(error="Catatan tidak ditemukan"), 404
    if note.directory is not None and note.directory.is_private:
        return jsonify(error="Catatan di direktori private tidak bisa dibagikan"), 403

    body = request.get_json(silent=True) or {}
    expires_at = None
    if body.get("expiresAt"):
        try:
            expires_at = datetime.fromisoformat(body["expiresAt"])
        except ValueError:
            return jsonify(error="expiresAt harus format ISO 8601"), 400

    link = ShareLink(note=note, token=secrets.token_hex(32), expires_at=expires_at)
    db.session.add(link)
    db.session.commit()
    return jsonify(_to_dict(link)), 201

@bp.delete("/share-links/<int:link_id>")
@login_required
def revoke_share_link(link_id):
    link = (ShareLink.query.join(Note).filter(ShareLink.id == link_id, Note.owner_id == g.user_id).first())
    if link is None:
        return jsonify(error="Link tidak ditemukan"), 404
    link.revoke(datetime.now(timezone.utc))
    db.session.commit()
    return "", 204