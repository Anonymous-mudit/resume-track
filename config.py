import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    DATABASE = str(BASE_DIR / "database" / "resumeiq.db")
    UPLOAD_DIR = str(BASE_DIR / "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True      # JavaScript cannot read the cookie
    SESSION_COOKIE_SAMESITE = "Lax"     # limits cross-site sending
    SESSION_COOKIE_SECURE = os.getenv("HTTPS") == "1"  # turn on when deployed
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    TEMPLATES_AUTO_RELOAD = os.getenv("HTTPS") != "1"
    SEND_FILE_MAX_AGE_DEFAULT = 0 if os.getenv("HTTPS") != "1" else 3600
