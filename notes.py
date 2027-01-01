from flask import Blueprint, request, jsonify, g
from extensions import db
from models import Note, NoteType, Directory
from auth import login_required

bp = Blueprint("notes", __name__, url_prefix="/api/notes")

def _to_dict(n):
    return {
        "id": n.id,
        "title": n.title,
        "content": n.content,
        "type": n.type.value,
        "directoryId": n.directory_id,
        "directoryPrivate": n.directory.is_private if n.directory else False,
        "createdAt": n.created_at.isoformat(),
        "updatedAt": n.updated_at.isoformat()
    }

def _find_owned(note_id):
    return Note.query.filter_by(id=note_id, owner_id=g.user_id).first()

@bp.get("/<int:note_id>")
@login_required
def get_note(note_id):
    n = _find_owned(note_id)
    if n is None:
        return jsonify(error="Catatan tidak ditemukan"), 404
    return jsonify(_to_dict(n))

@bp.post("")
@login_required
def create_note():
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "").strip()
    content = body.get("content")
    if not title or content is None:
        return jsonify(error="Judul dan isi wajib diisi"), 400

    directory = None
    if body.get("directoryId") is not None:
        directory = Directory.query.filter_by(id=body["directoryId"], owner_id=g.user_id).first()
        if directory is None:
            return jsonify(error="Direktori tidak ditemukan"), 404

    try:
        note_type = NoteType[body["type"]] if body.get("type") else NoteType.GENERAL
    except KeyError:
        return jsonify(error="Tipe catatan tidak valid"), 400

    from models import User
    n = Note(owner=User.query.get(g.user_id), directory=directory, title=title, content=content, type=note_type)
    db.session.add(n)
    db.session.commit()
    return jsonify(_to_dict(n)), 201

@bp.patch("/<int:note_id>")
@login_required
def update_note(note_id):
    n = _find_owned(note_id)
    if n is None:
        return jsonify(error="Catatan tidak ditemukan"), 404

    body = request.get_json(silent=True) or {}

    if "title" in body and body["title"] is not None:
        title = body["title"].strip()
        if not title:
            return jsonify(error="Judul tidak boleh kosong"), 400
        n.title = title
    if body.get("content") is not None:
        n.content = body["content"]
    if body.get("type"):
        try:
            n.type = NoteType[body["type"]]
        except KeyError:
            return jsonify(error="Tipe catatan tidak valid"), 400

    target = "unset"
    if body.get("moveToRoot"):
        target = None
    elif body.get("directoryId") is not None:
        target = Directory.query.filter_by(id=body["directoryId"], owner_id=g.user_id).first()
        if target is None:
            return jsonify(error="Target tidak ditemukan"), 404

    if target != "unser":
        try:
            n.move_to(target)
        except PermissionError as e:
            return jsonify(error=str(e)), 403

    db.session.commit()
    return jsonify(_to_dict(n))

@bp.delete("/<int:note_id>")
@login_required
def delete_note(note_id):
    n = _find_owned(note_id)
    if n is Note:
        return jsonify(error="Catatan tidak ditemukan"), 404
    db.session.delete(n)
    db.session.commit()
    return "", 204
        