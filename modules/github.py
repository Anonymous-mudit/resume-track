import os
import re
import requests
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from database.db import get_db
from modules.auth import login_required
from modules.common import find_skills

github = Blueprint("github", __name__)
API = "https://api.github.com"

def _gh_get(path, token=None, raw=False, **params):
    accept = "application/vnd.github.raw+json" if raw else "application/vnd.github+json"
    headers = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = requests.get(API + path, params=params, timeout=10, headers=headers)
    if raw and r.status_code == 404:  # repository has no README
        return ""
    r.raise_for_status()
    return r.text if raw else r.json()

def fetch_profile(token=None, username=None):
    """Fetch public profile metadata (never stores any token)."""
    if token:
        data = _gh_get("/user", token=token)
    elif username:
        data = _gh_get(f"/users/{username}")
    else:
        return {}
    return {
        "username": data.get("login", username or ""),
        "display_name": data.get("name") or data.get("login", ""),
        "avatar_url": data.get("avatar_url", ""),
    }

def fetch_repos(token):
    """Read your 30 most recently updated own repositories. The token is never saved or logged."""
    found = []
    for repo in _gh_get("/user/repos", token=token, affiliation="owner", sort="updated", per_page=30):
        if repo["fork"]:  # a fork is mostly someone else's work
            continue
        name = repo["full_name"]
        langs = _gh_get(f"/repos/{name}/languages", token=token)
        readme = _gh_get(f"/repos/{name}/readme", token=token, raw=True)[:20000]
        found.append((name, repo["name"], repo["description"] or "", ", ".join(langs),
                      repo["html_url"], readme, repo["updated_at"][:10], int(repo["private"])))
    return found

def fetch_public_repos(username):
    """Read up to 30 recently updated public non-fork repositories for a GitHub username."""
    clean = username.strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", clean):
        raise ValueError("Invalid GitHub username format.")
    found = []
    for repo in _gh_get(f"/users/{clean}/repos", type="owner", sort="updated", per_page=30):
        if repo["fork"]:
            continue
        name = repo["full_name"]
        try:
            langs = _gh_get(f"/repos/{name}/languages")
        except requests.RequestException:
            langs = {}
        try:
            readme = _gh_get(f"/repos/{name}/readme", raw=True)[:20000]
        except requests.RequestException:
            readme = ""
        found.append((name, repo["name"], repo["description"] or "", ", ".join(langs),
                      repo["html_url"], readme, repo["updated_at"][:10], int(repo["private"])))
    return found

def readiness(repo):
    """Simple documented rules. They check what is written, not how good the project is."""
    readme = repo["readme"] or ""
    checks = [
        (repo["description"], "Add a repository description."),
        (readme, "Add a README."),
        (len(readme) > 300, "Explain what the project does in the README."),
        (re.search(r"\b(install|installation|setup|getting started|how to run)\b", readme, re.I), "Add setup instructions."),
        (find_skills(readme), "Name the technologies you used."),
        (re.search(r"!\[|<img|\bdemo\b|\bscreenshot", readme, re.I), "Add a screenshot or demo link."),
    ]
    return [tip for passed, tip in checks if not passed]

def selected_repos(user_id):
    return get_db().execute("SELECT * FROM repos WHERE user_id=? AND selected=1", (user_id,)).fetchall()

def project_line(repo):
    """Only facts reported by GitHub go into a draft."""
    parts = [f"- {repo['name']}"]
    if repo["description"]:
        parts.append(f": {repo['description']}")
    if repo["languages"]:
        parts.append(f" (Languages: {repo['languages']})")
    return " ".join("".join(parts).split())

def _save_repos(db, uid, found):
    for row in found:
        db.execute("""INSERT INTO repos (user_id,full_name,name,description,languages,url,readme,updated,private)
            VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (user_id,full_name) DO UPDATE SET
            description=excluded.description, languages=excluded.languages, readme=excluded.readme,
            updated=excluded.updated, private=excluded.private""", (uid, *row))

def _save_connection(db, uid, profile, auth_mode, repo_count):
    username = profile.get("username", "")
    display = profile.get("display_name", username)
    avatar = profile.get("avatar_url", "")
    db.execute("""INSERT INTO github_connections (user_id,username,display_name,avatar_url,auth_mode,last_synced_at,repo_count)
        VALUES (?,?,?,?,?,CURRENT_TIMESTAMP,?)
        ON CONFLICT (user_id) DO UPDATE SET
        username=excluded.username, display_name=excluded.display_name, avatar_url=excluded.avatar_url,
        auth_mode=excluded.auth_mode, last_synced_at=CURRENT_TIMESTAMP, repo_count=excluded.repo_count""",
        (uid, username, display, avatar, auth_mode, repo_count))

@github.route("/github", methods=["GET", "POST"])
@login_required
def index():
    db, uid = get_db(), g.user["id"]
    if request.method == "POST":
        mode = request.form.get("mode", "token")
        token = request.form.get("token", "").strip()
        username = request.form.get("username", "").strip().lstrip("@")
        if mode == "env":
            token = os.getenv("GITHUB_TOKEN", "").strip()
            mode = "token"
            if not token:
                flash("No GITHUB_TOKEN is configured in your local .env file.", "error")
                return redirect(url_for("github.index"))
        try:
            if mode == "public":
                if not username:
                    flash("Enter a GitHub username to sync public repositories.", "error")
                    return redirect(url_for("github.index"))
                found = fetch_public_repos(username)
                try:
                    profile = fetch_profile(username=username)
                except requests.RequestException:
                    profile = {"username": username, "display_name": username, "avatar_url": ""}
                auth_mode = "public"
            else:
                if not token:
                    flash("Enter a Personal Access Token or switch to public username sync.", "error")
                    return redirect(url_for("github.index"))
                found = fetch_repos(token)
                try:
                    profile = fetch_profile(token=token)
                except requests.RequestException:
                    profile = {"username": "", "display_name": "Connected account", "avatar_url": ""}
                auth_mode = "token"
        except ValueError as err:
            flash(str(err), "error")
        except (requests.RequestException, UnicodeError) as error:
            code = getattr(getattr(error, "response", None), "status_code", None)
            reason = {
                401: "GitHub rejected the token.",
                403: "Permission denied or GitHub rate limit reached.",
                404: "GitHub username not found.",
                429: "Rate limit reached. Try again later."
            }.get(code, "Could not reach GitHub.")
            flash(reason + " Your saved repositories are unchanged.", "error")
        else:
            _save_repos(db, uid, found)
            _save_connection(db, uid, profile, auth_mode, len(found))
            db.commit()
            flash(f"Synced {len(found)} repositories from GitHub.", "success")
        return redirect(url_for("github.index"))

    rows = db.execute("SELECT * FROM repos WHERE user_id=? ORDER BY selected DESC, updated DESC", (uid,)).fetchall()
    conn = db.execute("SELECT * FROM github_connections WHERE user_id=?", (uid,)).fetchone()
    lang_counts = {}
    selected_count = 0
    enriched = []
    for r in rows:
        tips = readiness(r)
        passed = 6 - len(tips)
        if r["selected"]:
            selected_count += 1
        for lang in (x.strip() for x in (r["languages"] or "").split(",") if x.strip()):
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
        enriched.append((r, tips, passed))
    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:8]
    return render_template(
        "github.html",
        repos=enriched,
        conn=conn,
        selected_count=selected_count,
        top_langs=top_langs,
        has_env_token=bool(os.getenv("GITHUB_TOKEN", "").strip()),
    )

@github.route("/github/select", methods=["POST"])
@login_required
def select():
    db, uid = get_db(), g.user["id"]
    db.execute("UPDATE repos SET selected=0 WHERE user_id=?", (uid,))
    for rid in request.form.getlist("repo"):
        db.execute("UPDATE repos SET selected=1 WHERE id=? AND user_id=?", (rid, uid))
    db.commit()
    flash("Selection saved. New drafts will include these projects.", "success")
    return redirect(url_for("github.index"))

@github.route("/github/disconnect", methods=["POST"])
@login_required
def disconnect():
    db, uid = get_db(), g.user["id"]
    db.execute("DELETE FROM github_connections WHERE user_id=?", (uid,))
    if request.form.get("remove_repos") == "1":
        db.execute("DELETE FROM repos WHERE user_id=?", (uid,))
        flash("GitHub account disconnected and synced repositories removed.", "success")
    else:
        flash("GitHub account disconnected. Your saved repositories were kept.", "success")
    db.commit()
    return redirect(url_for("github.index"))
