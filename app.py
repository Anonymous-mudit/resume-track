from flask import Flask, flash, g, redirect, render_template, request, url_for
from flask_wtf import CSRFProtect

from config import Config
from database.db import close_db, get_db, init_db
from modules.applications import apps
from modules.resumes import resumes
from modules.github import github
from modules.job_analyzer import job_analyzer
from modules.auth import auth, login_required

csrf = CSRFProtect()


def create_app(test_config=None):
    """Build the Flask app. Tests pass their own settings in test_config."""
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(test_config or {})
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing. See README.md, 'Setup'.")

    csrf.init_app(app)
    app.register_blueprint(auth)
    app.register_blueprint(resumes)
    app.register_blueprint(apps)
    app.register_blueprint(github)
    app.register_blueprint(job_analyzer)
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()

    @app.route("/")
    def home():
        return redirect(url_for("dashboard"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        uid, db = (g.user["id"],), get_db()
        one = lambda sql: db.execute(sql, uid).fetchone()[0]
        mine = "FROM events e JOIN links l ON l.id=e.link_id JOIN applications a ON a.id=l.application_id WHERE a.user_id=?"
        counts = {
            "Resumes": one("SELECT COUNT(*) FROM resumes WHERE user_id=?"),
            "Approved versions": one("SELECT COUNT(*) FROM versions WHERE user_id=? AND approved_at IS NOT NULL"),
            "Applications": one("SELECT COUNT(*) FROM applications WHERE user_id=?"),
            "Active links": one("SELECT COUNT(*) FROM links l JOIN applications a ON a.id=l.application_id WHERE a.user_id=? "
                                "AND revoked_at IS NULL AND (expires_on IS NULL OR expires_on >= date('now'))"),
            "Visits (not automated)": one(f"SELECT COUNT(*) {mine} AND type='visit' AND automated=0"),
            "Download requests (not automated)": one(f"SELECT COUNT(*) {mine} AND type='download' AND automated=0")}
        recent = db.execute(f"SELECT a.company, a.id AS application_id, e.type, e.at, e.automated {mine} ORDER BY e.id DESC LIMIT 10", uid).fetchall()
        recent_apps = db.execute("SELECT id, company, title, status FROM applications WHERE user_id=? ORDER BY id DESC LIMIT 5", uid).fetchall()
        recent_resumes = db.execute("SELECT id, filename, created_at FROM resumes WHERE user_id=? ORDER BY id DESC LIMIT 5", uid).fetchall()
        status_rows = db.execute("SELECT status, COUNT(*) AS n FROM applications WHERE user_id=? GROUP BY status", uid).fetchall()
        status_chart = {"labels": [r["status"] for r in status_rows], "values": [r["n"] for r in status_rows]}
        activity_rows = db.execute(f"""
            SELECT substr(e.at, 1, 10) AS day,
                   SUM(CASE WHEN e.type='visit' AND e.automated=0 THEN 1 ELSE 0 END) AS visits,
                   SUM(CASE WHEN e.type='download' AND e.automated=0 THEN 1 ELSE 0 END) AS downloads
            {mine}
            GROUP BY day ORDER BY day DESC LIMIT 7
        """, uid).fetchall()
        activity_rows = list(reversed(activity_rows))
        activity_chart = {
            "labels": [r["day"] for r in activity_rows],
            "visits": [r["visits"] for r in activity_rows],
            "downloads": [r["downloads"] for r in activity_rows],
        }
        github_conn = db.execute("SELECT username, repo_count, last_synced_at FROM github_connections WHERE user_id=?", uid).fetchone()
        return render_template(
            "dashboard.html",
            counts=counts,
            recent=recent,
            recent_apps=recent_apps,
            recent_resumes=recent_resumes,
            status_chart=status_chart,
            activity_chart=activity_chart,
            github_conn=github_conn,
        )

    @app.errorhandler(413)
    def too_large(error):
        flash("The file is larger than 5 MB.", "error")
        return redirect(url_for("resumes.index"))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, use_reloader=True)
