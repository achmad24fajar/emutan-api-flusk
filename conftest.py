# Sengaja di root: pytest memasukkan folder ini ke sys.path sehingga modul app bisa di-import.
import pytest

from app import create_app
from auth import _issue_token
from config import Config
from extensions import db
from models import Directory, Note, ShareLink, User


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-minimal-32-karakter!"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"  # jangan pernah menyentuh DB dev


@pytest.fixture
def app():
    return create_app(TestConfig)


@pytest.fixture
def client(app):
    return app.test_client()


class Seed:
    """Isi DB langsung, supaya tiap tes tidak bergantung pada endpoint lain."""

    def __init__(self, app):
        self.app = app

    def add(self, obj):
        with self.app.app_context():
            db.session.add(obj)
            db.session.commit()
            return obj.id

    def user(self, email):
        return self.add(User(email=email, name="User", password_hash="x"))

    def directory(self, owner_id, name="Dir", **kw):
        return self.add(Directory(owner_id=owner_id, name=name, **kw))

    def note(self, owner_id, title="Judul", content="Isi", **kw):
        return self.add(Note(owner_id=owner_id, title=title, content=content, **kw))

    def link(self, note_id, token="tok", **kw):
        return self.add(ShareLink(note_id=note_id, token=token, **kw))

    def get(self, model, id_):
        with self.app.app_context():
            return db.session.get(model, id_)

    def all(self, model):
        with self.app.app_context():
            return db.session.query(model).all()

    def headers(self, user_id):
        with self.app.app_context():
            return {"Authorization": f"Bearer {_issue_token(user_id)[0]}"}


@pytest.fixture
def seed(app):
    return Seed(app)


@pytest.fixture
def me(seed):
    return seed.user("me@example.com")


@pytest.fixture
def other(seed):
    return seed.user("other@example.com")


@pytest.fixture
def auth(seed, me):
    return seed.headers(me)
