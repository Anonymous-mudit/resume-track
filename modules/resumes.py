import hashlib, re, secrets, tempfile
import pymupdf
from flask import Blueprint, flash, g, make_response, redirect, render_template, request, send_file, url_for
from database.db import get_db
from modules.auth import login_required
from modules.common import confirmed_skills, find_skills, folder, owned, user_certifications
from modules.github import project_line, selected_repos
from modules.resume_templates import TEMPLATES, extract_clean_resume, render_resume_pdf

resumes = Blueprint("resumes", __name__)

def _norm(text):
    return " ".join(re.sub(r"(\|\||^contact:|[_*•\-]+)", " ", (text or "").lower()).split())

def check_lines(content, source, confirmed):
    """Label each line: 'verified' (in your resume), 'review' (new wording), 'unsupported' (unknown skill)."""
    flat = _norm(source)
    known = set(find_skills(source)) | set(find_skills(confirmed))
    result = []
    for line in filter(None, (x.strip() for x in content.splitlines())):
        if line.startswith("# "):
            continue
        extra = [s for s in find_skills(line) if s not in known]
        clean = _norm(line)
        label = "unsupported" if extra else "verified" if (clean and clean in flat) else "review"
        result.append((label, line, ", ".join(extra)))
    return result

def make_pdf(content, path, template="classic_serif"):
    """Generate a clean, ATS-friendly PDF using the selected resume template."""
    render_resume_pdf(content, path, template=template)

def quality_tips(content):
    """Actionable rule-based suggestions for improving a resume draft."""
    lower = content.lower()
    tips = []
    for h in ("Skills", "Projects", "Education"):
        if f"# {h.lower()}" not in lower:
            tips.append(f"No '# {h}' section found. Consider adding one for clearer structure.")
    if not re.search(r"\b20\d{2}\b|\b19\d{2}\b", content):
        tips.append("No dates/years detected. Add graduation or project dates where appropriate.")
    if len(content.split()) < 80:
        tips.append("This draft is quite short. Consider expanding relevant project descriptions.")
    return tips

@resumes.route("/resumes", methods=["GET", "POST"])
@login_required
def index():
    db = get_db()
    if request.method == "POST":
        file = request.files.get("pdf")
        data = file.read() if file else b""
        try:
            if not file or not file.filename.lower().endswith(".pdf") or not data.startswith(b"%PDF-"):
                raise ValueError
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                text = "\n".join(page.get_text() for page in doc).strip()
        except Exception:
            flash("Upload a valid, unprotected PDF file.", "error")
        else:
            stored = secrets.token_hex(16) + ".pdf"
            (folder("original") / stored).write_bytes(data)
            db.execute("INSERT INTO resumes (user_id,filename,stored,size,sha256,text) VALUES (?,?,?,?,?,?)",
                       (g.user["id"], file.filename, stored, len(data), hashlib.sha256(data).hexdigest(), text))
            db.commit()
            flash("Resume uploaded." if text else "Saved, but no text was found. It may be a scan; OCR is not supported.",
                  "success" if text else "error")
        return redirect(url_for("resumes.index"))
    mine = lambda t: db.execute(f"SELECT * FROM {t} WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    certs = user_certifications(g.user["id"])
    return render_template("resumes.html", resumes=mine("resumes"), versions=mine("versions"),
                           skills=confirmed_skills(), certs=certs)

@resumes.route("/resumes/<int:rid>")
@login_required
def detail(rid):
    row = owned("resumes", rid)
    detected_skills = find_skills(row["text"])
    return render_template("resume_details.html", r=row, detected_skills=detected_skills)

@resumes.route("/skills", methods=["POST"])
@login_required
def skills():
    get_db().execute("INSERT OR REPLACE INTO profile VALUES (?,?)", (g.user["id"], request.form["skills"][:2000]))
    get_db().commit()
    flash("Skills saved.", "success")
    return redirect(url_for("resumes.index"))

@resumes.route("/certifications", methods=["POST"])
@login_required
def add_cert():
    title = request.form.get("title", "").strip()[:120]
    issuer = request.form.get("issuer", "").strip()[:100]
    year = request.form.get("year", "").strip()[:10]
    url = request.form.get("url", "").strip()[:300]
    if url and not url.startswith(("http://", "https://")):
        flash("Certification URL must start with http:// or https://", "error")
        return redirect(url_for("resumes.index"))
    if not title:
        flash("Certification title is required.", "error")
    else:
        db = get_db()
        db.execute("INSERT INTO certifications (user_id,title,issuer,year,url) VALUES (?,?,?,?,?)",
                   (g.user["id"], title, issuer, year, url))
        db.commit()
        flash("Certification added.", "success")
    return redirect(url_for("resumes.index"))

@resumes.route("/certifications/<int:cid>/delete", methods=["POST"])
@login_required
def delete_cert(cid):
    owned("certifications", cid)
    get_db().execute("DELETE FROM certifications WHERE id=? AND user_id=?", (cid, g.user["id"]))
    get_db().commit()
    flash("Certification removed.", "success")
    return redirect(url_for("resumes.index"))

@resumes.route("/resumes/<int:rid>/<action>", methods=["GET", "POST"])
@login_required
def action(rid, action):
    row, db = owned("resumes", rid), get_db()
    path = folder("original") / row["stored"]
    if action == "download":
        return send_file(path, as_attachment=True, download_name=row["filename"])
    if request.method == "POST" and action == "delete":
        db.execute("DELETE FROM resumes WHERE id=?", (rid,))
        path.unlink(missing_ok=True)
        flash("Resume deleted. Existing drafts and versions were kept.", "success")
    elif request.method == "POST" and action == "draft":
        repos = selected_repos(g.user["id"])
        clean_text = extract_clean_resume(row["text"]) or row["text"]
        # Default draft matches the exact uploaded resume. Users can append GitHub projects or certifications in the builder.
        source_parts = [clean_text]
        if repos:
            source_parts.append("\n".join(project_line(r) for r in repos))
        certs = user_certifications(g.user["id"])
        if certs:
            source_parts.append("\n".join(f"- {c['title']} - {c['issuer']} ({c['year']})" for c in certs))
        cur = db.execute(
            "INSERT INTO versions (user_id,title,content,source_text,template) VALUES (?,?,?,?,?)",
            (g.user["id"], "Draft from " + row["filename"], clean_text, "\n".join(source_parts), "classic_serif"),
        )
        for r in repos:
            db.execute("INSERT INTO version_projects VALUES (?,?,?,?)", (cur.lastrowid, r["name"], r["url"], r["languages"]))
        db.commit()
        flash("Draft created matching your uploaded resume. Pick a template or edit anytime.", "success")
        return redirect(url_for("resumes.version", vid=cur.lastrowid))
    db.commit()
    return redirect(url_for("resumes.index"))

@resumes.route("/versions/<int:vid>", methods=["GET", "POST"])
@login_required
def version(vid):
    row, db = owned("versions", vid), get_db()
    chosen_template = row["template"] if "template" in row.keys() and row["template"] in TEMPLATES else "classic_serif"
    if request.method == "POST" and not row["approved_at"]:
        content = request.form.get("content", row["content"])[:20000]
        title = request.form.get("title", row["title"])[:100]
        tmpl = request.form.get("template", chosen_template)
        if tmpl not in TEMPLATES:
            tmpl = "classic_serif"

        if "append_github" in request.form:
            repos = selected_repos(g.user["id"])
            if repos:
                extra_lines = [project_line(r) for r in repos if r["name"].lower() not in content.lower()]
                if extra_lines:
                    content = content.rstrip() + "\n\n# PROJECTS FROM GITHUB\n" + "\n".join(extra_lines)
                    flash(f"Appended {len(extra_lines)} selected GitHub project(s).", "success")
                else:
                    flash("Your selected GitHub projects are already in this draft.", "success")
            else:
                flash("No GitHub projects selected. Select repos on the GitHub page first.", "error")
        elif "append_certs" in request.form:
            certs = user_certifications(g.user["id"])
            if certs:
                lines = []
                for c in certs:
                    if c["title"].lower() in content.lower():
                        continue
                    part = f"- {c['title']}"
                    if c["issuer"]:
                        part += f" - {c['issuer']}"
                    if c["year"]:
                        part += f" ({c['year']})"
                    lines.append(part)
                if lines:
                    if "# certifications" not in content.lower():
                        content = content.rstrip() + "\n\n# CERTIFICATIONS\n" + "\n".join(lines)
                    else:
                        content = content.rstrip() + "\n" + "\n".join(lines)
                    flash(f"Appended {len(lines)} certification(s).", "success")
                else:
                    flash("All saved certifications are already in this draft.", "success")
            else:
                flash("No certifications saved yet on the Resumes page.", "error")
        elif "format_clean" in request.form:
            content = extract_clean_resume(content) or content
            flash("Cleaned headings, bullets, and spacing while keeping your text unchanged.", "success")

        db.execute("UPDATE versions SET title=?, content=?, template=? WHERE id=?", (title, content, tmpl, vid))
        checks = check_lines(content, row["source_text"], confirmed_skills())
        if "approve" in request.form:
            if not content.strip() or any(c[0] == "unsupported" for c in checks):
                flash("Fix unsupported or empty content before approving.", "error")
            elif any(c[0] == "review" for c in checks) and "reviewed" not in request.form:
                flash("Tick the box to confirm the lines that need review are true.", "error")
            else:
                stored = secrets.token_hex(16) + ".pdf"
                path = folder("generated") / stored
                make_pdf(content, path, template=tmpl)
                db.execute("UPDATE versions SET stored=?, sha256=?, approved_at=CURRENT_TIMESTAMP WHERE id=?",
                           (stored, hashlib.sha256(path.read_bytes()).hexdigest(), vid))
                flash("Resume version approved and PDF generated.", "success")
        elif "append_github" not in request.form and "append_certs" not in request.form and "format_clean" not in request.form:
            flash("Draft saved.", "success")
        db.commit()
        return redirect(url_for("resumes.version", vid=vid))

    checks = check_lines(row["content"], row["source_text"], confirmed_skills())
    counts = {
        "verified": sum(1 for c in checks if c[0] == "verified"),
        "review": sum(1 for c in checks if c[0] == "review"),
        "unsupported": sum(1 for c in checks if c[0] == "unsupported"),
    }
    return render_template(
        "version.html",
        v=row,
        template_id=chosen_template,
        templates=TEMPLATES,
        tips=quality_tips(row["content"]),
        checks=checks,
        counts=counts,
    )

@resumes.route("/versions/<int:vid>/preview.pdf")
@login_required
def preview_pdf(vid):
    """Stream a live PDF preview of the saved draft or approved version using its chosen template."""
    row = owned("versions", vid)
    if row["approved_at"] and row["stored"]:
        resp = make_response(send_file(folder("generated") / row["stored"], mimetype="application/pdf", max_age=0))
        resp.headers["Cache-Control"] = "no-store"
        return resp
    tmpl = row["template"] if "template" in row.keys() and row["template"] in TEMPLATES else "classic_serif"
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        tmp_path = tf.name
    try:
        make_pdf(row["content"], tmp_path, template=tmpl)
        with open(tmp_path, "rb") as tf_read:
            data = tf_read.read()
    finally:
        import os
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    resp = make_response(data)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = "inline; filename=preview.pdf"
    resp.headers["Cache-Control"] = "no-store"
    return resp

@resumes.route("/versions/<int:vid>/pdf")
@login_required
def pdf(vid):
    row = owned("versions", vid)
    if not row["stored"]:
        return redirect(url_for("resumes.version", vid=vid))
    return send_file(folder("generated") / row["stored"], as_attachment=True, download_name="resume.pdf")
