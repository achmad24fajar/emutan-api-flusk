import os
from flask import Flask
from sqlalchemy import event
from sqlalchemy.engine import Engine
from dotenv import load_dotenv

load_dotenv()

from config import Config
from extensions import db

@event.listens_for(Engine, "connect")
def _enable_sqlite_fk(dbapi_connection, connection_record):
    if "sqlite3" in type(dbapi_connection).__module__:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(os.path.join(app.instance_path, "data"), exist_ok=True)
    db.init_app(app)

    from auth import bp as auth_bp
    from directories import bp as directories_bp
    from notes import bp as notes_bp
    from preferences import bp as preferences_bp
    from shares import bp as shares_bp
    from public import bp as public_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(directories_bp)
    app.register_blueprint(notes_bp)
    app.register_blueprint(preferences_bp)
    app.register_blueprint(shares_bp)
    app.register_blueprint(public_bp)

    @app.get("/actuator/health")
    def health():
        return {"status": "UP"}

    with app.app_context():
        db.create_all()

    @app.cli.command("send-deletion-reminders")
    def send_deletion_reminders_command():
        from jobs import send_deletion_reminders
        print(f"{send_deletion_reminders()} pengingat dikirim")

    @app.cli.command("run-scheduled-deletions")
    def run_secheduled_deletions_command():
        from jobs import run_scheduled_deletions
        print(f"{run_scheduled_deletions()} diraktori dihapus")

    return app

if __name__ == "__main__":
    debug = os.environ.get("ENV", "local") == "local"
    create_app().run(debug=debug, port=8080)
