import hashlib, json, re, secrets, shutil, time
from datetime import date, datetime, timezone
from flask import Blueprint, abort, flash, g, make_response, redirect, render_template, request, send_file, url_for
from database.db import get_db
from modules.auth import login_required
from modules.common import confirmed_skills, find_skills, folder, owned
from modules.github import selected_repos

apps = Blueprint("apps", __name__)
STATUSES = ["Interested", "Preparing", "Applied", "Interview", "Assessment", "Rejected", "Offer", "Withdrawn"]
BOTS = re.compile(r"bot|crawl|spider|preview|scanner|curl|wget|python|facebookexternalhit", re.I)
hits = {}  # in-memory rate limit; addresses are never saved to the database

def compare(jd, version):
    wanted = find_skills(jd)
    in_resume = set(find_skills(version["content"] if version else ""))
    confirmed = set(find_skills(confirmed_skills()))
    projects = set(find_skills(" ".join(r["languages"] for r in selected_repos(g.user["id"]))))
    return {"In the selected resume": [s for s in wanted if s in in_resume],
            "Confirmed by you, not in this resume": [s for s in wanted if s in confirmed - in_resume - projects],
            "Used in selected GitHub projects": [s for s in wanted if s in projects],
            "Not found in your profile": [s for s in wanted if s not in confirmed | in_resume | projects]}

@apps.route("/applications", methods=["GET", "POST"])
@login_required
def index():
    db = get_db()
    if request.method == "POST":
        company, title = request.form["company"].strip()[:100], request.form["title"].strip()[:100]
        if company and title:
            cur = db.execute("INSERT INTO applications (user_id,company,title,jd,status,notes) VALUES (?,?,?,?,?,'')",
                             (g.user["id"], company, title, request.form["jd"][:20000], "Interested"))
            db.commit()
            return redirect(url_for("apps.detail", aid=cur.lastrowid))
        flash("Company and job title are required.", "error")
    q, status = request.args.get("q", ""), request.args.get("status", "")
    rows = db.execute("SELECT * FROM applications WHERE user_id=? AND (company || ' ' || title) LIKE ? "
                      "AND (?='' OR status=?) ORDER BY id DESC", (g.user["id"], f"%{q}%", status, status)).fetchall()
    return render_template("applications.html", rows=rows, statuses=STATUSES)

@apps.route("/applications/<int:aid>", methods=["GET", "POST"])
@login_required
def detail(aid):
    a, db = owned("applications", aid), get_db()
    snap = json.loads(a["snapshot"]) if a["snapshot"] else None
    if request.method == "POST":
        status = request.form["status"] if request.form["status"] in STATUSES else a["status"]
        # After submission the job description and resume version are locked.
        jd = a["jd"] if snap else request.form["jd"][:20000]
        vid = a["version_id"] if snap else request.form.get("version_id", type=int)
        v = owned("versions", vid) if vid else None
        if v and not v["approved_at"]:
            abort(400)
        if status == "Applied" and not snap:
            if not v:
                flash("Choose an approved resume version before marking as Applied.", "error")
                return redirect(url_for("apps.detail", aid=aid))
            copy = secrets.token_hex(16) + ".pdf"
            shutil.copy(folder("generated") / v["stored"], folder("snapshots") / copy)
            snap = {"date": date.today().isoformat(), "jd": jd, "resume": v["title"], "content": v["content"],
                    "sha256": v["sha256"], "file": copy,
                    "projects": [dict(p) for p in db.execute("SELECT name,url,languages FROM version_projects WHERE version_id=?", (vid,))
                                 if p["name"] in v["content"]], "skills": compare(jd, v)}
        db.execute("UPDATE applications SET status=?, jd=?, version_id=?, notes=?, snapshot=? WHERE id=?",
                   (status, jd, vid, request.form["notes"][:5000], json.dumps(snap) if snap else None, aid))
        db.commit()
        return redirect(url_for("apps.detail", aid=aid))
    version = owned("versions", a["version_id"]) if a["version_id"] else None
    versions = db.execute("SELECT * FROM versions WHERE user_id=? AND approved_at IS NOT NULL", (g.user["id"],)).fetchall()
    links = db.execute("SELECT * FROM links WHERE application_id=? ORDER BY id DESC", (aid,)).fetchall()
    events = db.execute("SELECT e.* FROM events e JOIN links l ON l.id=e.link_id WHERE l.application_id=? "
                        "ORDER BY e.id DESC", (aid,)).fetchall()
    return render_template("application.html", a=a, snap=snap, versions=versions, links=links, events=events,
                           statuses=STATUSES, skills=compare(a["jd"], version), today=date.today().isoformat())

@apps.route("/applications/<int:aid>/delete", methods=["POST"])
@login_required
def delete(aid):
    a = owned("applications", aid)
    if a["snapshot"]:
        (folder("snapshots") / json.loads(a["snapshot"])["file"]).unlink(missing_ok=True)
    get_db().execute("DELETE FROM applications WHERE id=?", (aid,))
    get_db().commit()
    return redirect(url_for("apps.index"))

@apps.route("/applications/<int:aid>/snapshot.pdf")
@login_required
def snapshot(aid):
    a = owned("applications", aid)
    if not a["snapshot"]:
        abort(404)
    return send_file(folder("snapshots") / json.loads(a["snapshot"])["file"], as_attachment=True)

@apps.route("/applications/<int:aid>/links", methods=["POST"])
@login_required
def create_link(aid):
    a, expires = owned("applications", aid), request.form.get("expires_on") or None
    if not a["version_id"]:
        flash("Save an approved resume version on this application first.", "error")
    else:
        if expires:
            date.fromisoformat(expires)
        token = secrets.token_urlsafe(24)
        get_db().execute("INSERT INTO links (application_id,version_id,token_hash,expires_on) VALUES (?,?,?,?)",
                         (aid, a["version_id"], hashlib.sha256(token.encode()).hexdigest(), expires))
        get_db().commit()
        flash("Copy this link now, it is shown only once: " + url_for("apps.public", token=token, _external=True), "success")
    return redirect(url_for("apps.detail", aid=aid))

@apps.route("/links/<int:lid>/revoke", methods=["POST"])
@login_required
def revoke(lid):
    row = get_db().execute("SELECT application_id FROM links WHERE id=?", (lid,)).fetchone() or abort(404)
    owned("applications", row["application_id"])
    get_db().execute("UPDATE links SET revoked_at=CURRENT_TIMESTAMP WHERE id=?", (lid,))
    get_db().commit()
    return redirect(url_for("apps.detail", aid=row["application_id"]))

@apps.route("/tracking")
@login_required
def tracking():
    db = get_db()
    today = datetime.now(timezone.utc).date().isoformat()
    rows = db.execute("""
        SELECT l.id, l.application_id, l.version_id, l.created_at, l.expires_on, l.revoked_at,
               a.company, a.title AS job_title, a.status AS app_status,
               v.title AS version_title,
               SUM(CASE WHEN e.type='visit' AND e.automated=0 THEN 1 ELSE 0 END) AS visits,
               SUM(CASE WHEN e.type='download' AND e.automated=0 THEN 1 ELSE 0 END) AS downloads,
               SUM(CASE WHEN e.automated=1 THEN 1 ELSE 0 END) AS automated_count,
               MAX(e.at) AS last_activity
        FROM links l
        JOIN applications a ON a.id = l.application_id
        JOIN versions v ON v.id = l.version_id
        LEFT JOIN events e ON e.link_id = l.id
        WHERE a.user_id = ?
        GROUP BY l.id
        ORDER BY l.id DESC
    """, (g.user["id"],)).fetchall()
    recent_events = db.execute("""
        SELECT e.id, e.link_id, e.type, e.automated, e.at, a.company, a.title AS job_title, a.id AS application_id
        FROM events e
        JOIN links l ON l.id = e.link_id
        JOIN applications a ON a.id = l.application_id
        WHERE a.user_id = ?
        ORDER BY e.id DESC LIMIT 25
    """, (g.user["id"],)).fetchall()
    return render_template("tracking.html", links=rows, events=recent_events, today=today)

@apps.route("/r/<token>")
@apps.route("/r/<token>/<any(file,download):kind>")
def public(token, kind=None):
    now, key = time.time(), request.remote_addr
    hits[key] = [t for t in hits.get(key, []) if now - t < 60] + [now]
    if len(hits[key]) > 60:
        abort(429)
    db = get_db()
    link = db.execute("SELECT l.*, v.stored FROM links l JOIN versions v ON v.id=l.version_id WHERE token_hash=?",
                      (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    today = datetime.now(timezone.utc).date().isoformat()
    if not link or link["revoked_at"] or (link["expires_on"] and link["expires_on"] < today):
        abort(404)
    if kind != "file":  # the embedded preview is not counted
        auto = request.method == "HEAD" or bool(BOTS.search(request.user_agent.string or "")) \
               or "prefetch" in request.headers.get("Sec-Purpose", "")
        db.execute("INSERT INTO events (link_id,type,automated) VALUES (?,?,?)",
                   (link["id"], "download" if kind else "visit", auto))
        db.commit()
    if kind:
        response = send_file(folder("generated") / link["stored"], mimetype="application/pdf",
                             as_attachment=kind == "download", download_name="resume.pdf", max_age=0)
    else:
        response = make_response(render_template("public.html", token=token))
    response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"})
    return response
