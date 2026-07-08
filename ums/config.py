import os

class Config:
    # Secret key for session management – in production use env variable
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key')
    # SQLite database – can be overridden with DATABASE_URL env var for MySQL/PostgreSQL
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', f"sqlite:///{os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'students.db'))}")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Mail settings for OTP simulation (console output)
    MAIL_SERVER = 'localhost'
    MAIL_PORT = 1025  # typical for mailhog or dummy server
    MAIL_DEFAULT_SENDER = 'no-reply@ums.example'
    # Upload folder for assignments, materials, etc.
    UPLOAD_FOLDER = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'uploads'))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB limit
