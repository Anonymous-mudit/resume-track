import re
from flask import Blueprint, g, render_template, request
from database.db import get_db
from modules.auth import login_required
from modules.common import confirmed_skills, find_skills, user_certifications
from modules.github import selected_repos

job_analyzer = Blueprint("job_analyzer", __name__)

SOFT_SKILLS = {"Communication", "Teamwork", "Problem Solving", "Agile"}

def _extract_sections(jd_text):
    """Split a job description into rough required, preferred, and responsibility blocks."""
    required_lines, preferred_lines, resp_lines = [], [], []
    current = "required"
    for raw in (jd_text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if re.match(r"^(preferred|nice to have|bonus|good to have|plus|optional)\b", low):
            current = "preferred"
            continue
        if re.match(r"^(responsibilities|what you.?ll do|duties|role overview|key tasks)\b", low):
            current = "resp"
            continue
        if re.match(r"^(requirements|required|qualifications|must have|skills|what we look for)\b", low):
            current = "required"
            continue
        if current == "preferred":
            preferred_lines.append(line)
        elif current == "resp":
            resp_lines.append(line)
        else:
            required_lines.append(line)
    return "\n".join(required_lines), "\n".join(preferred_lines), resp_lines

def analyze_jd(jd_text, resume_text="", confirmed_text="", repos=None, certs=None, custom_title=""):
    """Rule-based job description analysis. Never invents skills or claims ATS accuracy."""
    repos = repos or []
    certs = certs or []

    title = custom_title.strip()
    if not title:
        for line in (jd_text or "").splitlines():
            clean = line.strip(" -•:")
            m = re.match(r"(?:job title|position|role)\s*[:\-]\s*(.+)", clean, re.I)
            if m:
                title = m.group(1).strip()[:100]
                break
            if 3 <= len(clean) <= 80:
                title = clean
                break

    req_block, pref_block, resp_lines = _extract_sections(jd_text)
    all_jd_skills = find_skills(jd_text)
    preferred_skills = [s for s in find_skills(pref_block) if s in all_jd_skills]
    required_skills = [s for s in find_skills(req_block) if s not in preferred_skills]
    if not required_skills:
        required_skills = [s for s in all_jd_skills if s not in preferred_skills]

    technologies = [s for s in all_jd_skills if s not in SOFT_SKILLS]

    responsibilities = [
        line.lstrip("-•*0123456789.) ").strip()
        for line in resp_lines
        if len(line.strip()) > 15
    ][:8]

    exp_matches = re.findall(
        r"\b(?:\d+\s*(?:\+|to|-)\s*\d*\s*years?(?:\s+of\s+experience)?|freshers?|entry[- ]level|internships?)\b",
        jd_text or "", re.I
    )
    experience = list(dict.fromkeys(m.strip() for m in exp_matches))[:5]

    resume_skills = set(find_skills(resume_text))
    confirmed_set = set(find_skills(confirmed_text))
    repo_lang_skills = set(find_skills(" ".join(r["languages"] or "" for r in repos)))
    repo_readme_skills = set(find_skills(" ".join((r["description"] or "") + " " + (r["readme"] or "") for r in repos)))
    cert_skills = set(find_skills(" ".join((c["title"] or "") + " " + (c["issuer"] or "") for c in certs)))

    evidence_skills = resume_skills | repo_lang_skills | cert_skills
    supported = [s for s in all_jd_skills if s in evidence_skills]
    mentioned_not_demo = [s for s in all_jd_skills if s in confirmed_set and s not in evidence_skills]
    needs_confirmation = [
        s for s in all_jd_skills
        if s in repo_readme_skills and s not in evidence_skills and s not in confirmed_set
    ]
    missing = [
        s for s in all_jd_skills
        if s not in evidence_skills and s not in confirmed_set and s not in repo_readme_skills
    ]

    # Transparent internal matching estimate (not an ATS score)
    total = len(all_jd_skills)
    matched = len(supported) + len(mentioned_not_demo) * 0.5
    estimate_pct = round((matched / total) * 100) if total else None

    suggestions = []
    if missing:
        suggestions.append(
            f"Consider building a small project or adding genuine experience with: {', '.join(missing[:4])}."
        )
    if mentioned_not_demo:
        suggestions.append(
            f"These confirmed skills aren't shown in the selected resume or GitHub languages yet: {', '.join(mentioned_not_demo[:4])}."
        )
    if needs_confirmation:
        suggestions.append(
            f"These skills appeared in your GitHub READMEs but aren't in your confirmed skills list: {', '.join(needs_confirmation[:4])}."
        )
    if not repos:
        suggestions.append("Select relevant GitHub repositories on the GitHub page to strengthen project evidence.")
    if not resume_text:
        suggestions.append("Upload a resume PDF or select an approved version for a full comparison.")
    if not suggestions and all_jd_skills:
        suggestions.append("Your selected resume and projects cover every detected skill in this job description.")

    return {
        "title": title or "Untitled Role",
        "required_skills": required_skills,
        "preferred_skills": preferred_skills,
        "technologies": technologies,
        "responsibilities": responsibilities,
        "experience": experience,
        "all_jd_skills": all_jd_skills,
        "supported": supported,
        "mentioned_not_demo": mentioned_not_demo,
        "needs_confirmation": needs_confirmation,
        "missing": missing,
        "estimate_pct": estimate_pct,
        "formula": f"({len(supported)} evidenced + 0.5 x {len(mentioned_not_demo)} confirmed-only) / {total} detected skills" if total else "No known skills detected in the pasted text",
        "suggestions": suggestions,
    }

@job_analyzer.route("/job-analysis", methods=["GET", "POST"])
@login_required
def index():
    db, uid = get_db(), g.user["id"]
    resumes = db.execute("SELECT id, filename, text FROM resumes WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
    versions = db.execute("SELECT id, title, content, approved_at FROM versions WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
    repos = selected_repos(uid)
    certs = user_certifications(uid)

    result = None
    jd_text = ""
    company = ""
    job_title = ""
    selected_source = ""

    if request.method == "POST":
        jd_text = request.form.get("jd", "")[:20000]
        company = request.form.get("company", "").strip()[:100]
        job_title = request.form.get("job_title", "").strip()[:100]
        selected_source = request.form.get("source", "")

        resume_text = ""
        if selected_source.startswith("r:"):
            rid = int(selected_source[2:])
            row = db.execute("SELECT text FROM resumes WHERE id=? AND user_id=?", (rid, uid)).fetchone()
            resume_text = row["text"] if row else ""
        elif selected_source.startswith("v:"):
            vid = int(selected_source[2:])
            row = db.execute("SELECT content FROM versions WHERE id=? AND user_id=?", (vid, uid)).fetchone()
            resume_text = row["content"] if row else ""
        elif versions:
            resume_text = versions[0]["content"]
        elif resumes:
            resume_text = resumes[0]["text"]

        result = analyze_jd(
            jd_text=jd_text,
            resume_text=resume_text,
            confirmed_text=confirmed_skills(),
            repos=repos,
            certs=certs,
            custom_title=job_title,
        )

    return render_template(
        "job_analysis.html",
        result=result,
        jd_text=jd_text,
        company=company,
        job_title=job_title,
        selected_source=selected_source,
        resumes=resumes,
        versions=versions,
        repo_count=len(repos),
        cert_count=len(certs),
    )
