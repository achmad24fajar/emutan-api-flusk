import enum
from datetime import datetime, timezone
from extensions import db

def now():
    return datetime.now(timezone.utc)

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    timezone = db.Column(db.String(50), nullable=False, default="Asia/Jakarta")
    created_at = db.Column(db.DateTime, default=now)

class UserPreference(db.Model):
    __tablename__ = "user_preferences"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    theme = db.Column(db.String(20), nullable=False, default="light")
    accent_color = db.Column(db.String(20), nullable=False, default="#0F8378")
    font = db.Column(db.String(50), nullable=False, default="plus-jakarta-sans")
    layout = db.Column(db.String(20), nullable=False, default="list")
    cover_image_url = db.Column(db.String(500))

    user = db.relationship("User", backref=db.backref("preference", uselist=False))

class Directory(db.Model):
    __tablename__ = "directories"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey("directories.id", ondelete="CASCADE"))
    name = db.Column(db.String(100), nullable=False)
    is_private = db.Column(db.Boolean, nullable=False, default=False)
    delete_at = db.Column(db.DateTime)
    reminder_sent_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=now)
    updated_at = db.Column(db.DateTime, default=now, onupdate=now)

    owner = db.relationship("User")
    parent = db.relationship("Directory", remote_side=[id], backref="children")

    @staticmethod
    def create(owner, parent, name, is_private):
        d = Directory(owner, parent=parent, name=name)
        d.is_private = is_private or (parent is not None and parent.is_private)
        return d

    def make_private(self):
        self.is_private = True

    def move_to(self, new_parent):
        self.parent = new_parent
        if new_parent is not None and new_parent.is_private:
            self.make_private()

    def schedule_deletion(self, delete_at):
        self.delete_at = delete_at
        self.reminder_sent_at = None

    def cancel_deletion(self):
        self.delete_at = None
        self.reminder_sent_at = None

class DeletionTrigger(enum.Enum):
    SCHEDULED = "SCHEDULED"
    MANUAL = "MANUAL"

class DeletionAuditLog(db.Model):
    __tablename__ = "deletion_autdit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.COlumn(db.Integer, db.ForeignKey("users.id"), nullable=False)
    directory_id = db.Column(db.Integer, nullable=False)
    note_count = db.Column(db.Integer, nullable=False)
    trigger_type = db.Column(db.Enum(DeletionTrigger), nullable=False)
    deleted_at = db.Column(db.DateTime, default=now)

class NoteType(enum.Enum):
    DIARY = "DIARY"
    MEETING = "MEETING"
    TODO = "TODO"
    GENERAL = "GENERAL"

class Note(db.Model):
    __tablename__ = "notes"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    directory_id = db.Column(db.Integer, db.ForeignKey("directories.id", ondelete="CASCADE"))
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    type = db.Column(db.Enum(NoteType), nullable=False, default=NoteType.GENERAL)
    created_at = db.Column(db.DateTime, default=now)
    updated_at = db.Column(db.DateTime, default=now, onupdate=now)

    owner = db.relationship("User")
    directory = db.relationship("Directory")

    def move_to(self, target):
        if self.directory is not None and self.directory.is_private:
            raise PermissionError("Catatan di direktori private tidak bisa dipindahkan")
        self.directory = target

class ShareLink(db.Model):
    __tablename__ = "share_links"

    id = db.Column(db.Integer, primary_key=True)
    note_id = db.Column(db.Integer, db.ForeignKey("noted.id", ondelete="CASCADE"), nullable=False)
    token = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime)
    revoked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=now)

    note = db.relationship("Note", backref="share_links")

    def is_active(self, at):
        return self.revoked_at is None and (self.expires_at is None or self.expires_at > at)

    def revoke(self, at):
        self.revoked_at = at

