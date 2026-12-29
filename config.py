import os

class Config:
    SECRET_KEY = os.environ.get("JWT_SECRET", "myjwt123")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///data/emutan-dev.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_EXPIRES_SECONDS = 3600