from flask import Blueprint, request, jsonify, g
from extensions import db
from models import Directory, DeletionAuditLog, DeletionTrigger, Note
from auth import login_required
from datetime import datetime, timezone
from helpers import _descendants

bp = Blueprint("directories", __name__, url_prefix="/api/directories")

def _to_dict(d):
    return {
        "id": d.id,
        "name": d.name,
        "parentId": d.parent_id,
        "isPrivate": d.is_private,
        "deleteAt": d.delete_at.isoformat() if d.delete_at else None,
        "createdAt": d.created_at.isoformat(),
    }

def _find_owned(dir_id):
    return Directory.query.filter_by(id=dir_id, owner_id=g.user_id).first()

@bp.get("")
@login_required
def list_directories():
    dirs = Directory.query.filter_by(owner_id=g.user_id).order_by(Directory.name).all()
    return jsonify([_to_dict(d) for d in dirs])

@bp.post("")
@login_required
def create_directory():
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    if not name:
        return jsonify(error="Nama direktori tidak boleh kosong"), 400

    parent = None
    if body.get("parentId") is not None:
        parent = _find_owned(body["parentId"])
        if parent is None:
            return jsonify(error="Direktori induk tidak ditemukan"), 404

    from models import User
    owner = User.query.get(g.user_id)
    d = Directory.create(owner, parent, name, bool(body.get("isPrivate", False)))
    db.session.add(d)
    db.session.commit()
    return jsonify(_to_dict(d)), 201

@bp.patch("/<int:dir_id>")
@login_required
def update_directory(dir_id):
    d = _find_owned(dir_id)
    if d is None:
        return jsonify(error="Direktory tidak di temukan"), 404

    body = request.get_json(silent=True) or {}

    if "name" in body and body["name"] is not None:
        name = body["name"].strip()
        if not name:
            return jsonify(error="Nama direktori tidak boleh kosong"), 400
        d.name = name

    if body.get("isPrivate") is False and d.is_private:
        return jsonify(error="Direktori private tidak bisa dibuat public lagi"), 400

    if body.get("moveToRoot"):
        d.move_to(None)
    elif body.get("parentId") is not None:
        new_parent = _find_owned(body["parentId"])
        if new_parent is None:
            return jsonify(error="Direktori induk tidak ditemukan"), 404
        p = new_parent
        while p is not None:
            if p.id == d.id:
                return jsonify(error="Direktori tidak bisa dipindah kedalam dirinya sendiri atau subdirektori nya"), 400
            p = p.parent
        d.move_to(new_parent)

    if body.get("isPrivate") is True:
        d.make_private()
    if d.is_private:
        for child in _descendants(d, g.user_id):
            child.make_private()

    db.session.commit()
    return jsonify(_to_dict(d))

@bp.delete("<int:dir_id>")
@login_required
def delete_directory(dir_id):
    d = _find_owned(dir_id)
    if d is None:
        return jsonify(error="Direktori tidak ditemukan"), 404

    ids = [d.id] + [child.id for child in _descendants(d, g.user_id)]
    note_count = Note.query.filter(Note.directory_id.in_(ids)).count()

    db.session.delete(d)
    db.session.add(DeletionAuditLog(
        user_id=g.user_id, directory_id=dir_id, note_count=note_count, trigger_type=DeletionTrigger.MANUAL
    ))
    db.session.commit()
    return "", 204

@bp.put("/<int:dir_id>/deletion-schedule")
@login_required
def schedule_deletion(dir_id):
    d = _find_owned(dir_id)
    if d is None:
        return jsonify(error="Direktori tidak ditemukan"), 404

    body = request.get_json(silent=True) or {}
    if not body.get("deleteAt"):
        return jsonify(error="deleteAt wajib diisi"), 400
    try:
        delete_at = datetime.fromisoformat(body["deleteAt"])
    except ValueError:
        return jsonify(error="deleteAt harus format ISO 8601, contoh 2027-01-15T00:00:00+07:00"), 400

    if delete_at.tzinfo is None:
        delete_at = delete_at.replace(tzinfo=timezone.utc)
    if delete_at <= datetime.now(timezone.utc):
        return jsonify(error="deleteAt harus di masa depan"), 400

    d.schedule_deletion(delete_at)
    db.session.commit()
    return jsonify(_to_dict(d))

@bp.delete("/<int:dir_id>/deletion-schedule")
@login_required
def cancel_deletion(dir_id):
    d = _find_owned(dir_id)
    if d is None:
        return jsonify(error="Direktori tidak ditemukan"), 404
    d.cancel_deletion()
    db.session.commit()
    return "", 204