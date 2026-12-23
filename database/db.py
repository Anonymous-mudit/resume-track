import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db():
    """One connection per request, stored on Flask's g object."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    db.executescript(schema)
    # Safe additive migration for existing databases
    cols = {r[1] for r in db.execute("PRAGMA table_info(versions)").fetchall()}
    if "template" not in cols:
        db.execute("ALTER TABLE versions ADD COLUMN template TEXT NOT NULL DEFAULT 'classic_serif'")
        db.commit()
