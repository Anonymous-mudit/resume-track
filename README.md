# ResumeIQ

Evidence-first resume intelligence, GitHub project readiness analysis, unique resume link tracking, and job application management.

Built with **Python Flask**, **SQLite**, **PyMuPDF**, **ReportLab**, **Chart.js**, and **Lucide icons** — completely free to develop and run locally.

---

## Features Implemented

- **Authentication & Security:** Register, login, logout, hashed passwords (`werkzeug.security`), HttpOnly/SameSite sessions, CSRF protection (`Flask-WTF`), and strict user ownership checks.
- **Interactive Dashboard:** Real SQLite metrics, **Chart.js** visualizations (Application status breakdown & non-automated link activity, rendered only when data exists), recent activity feeds, and GitHub connection status.
- **Resume & Profile Management:** Upload PDF resumes (max 5 MB, `%PDF-` validation), preserve original files untouched with SHA-256 checksums, PyMuPDF text extraction, dedicated Resume Details page, confirmed skills, and **certifications** records.
- **GitHub Integration:** Connect via **Public Username** (no token needed!) OR **Personal Access Token** (public + private repos, never stored in SQLite or exposed to frontend). Also supports optional `GITHUB_TOKEN` in your local `.env` for one-click re-sync. Includes live repo filtering, language summary, and 6-point README readiness checks with progress bars.
- **Job Description Analysis:** Dedicated `/job-analysis` tool extracting job title, required skills, preferred skills, technologies, responsibilities, and experience requirements. Compares against your resume, confirmed skills, selected GitHub projects, and certifications into 4 honest categories plus a transparent internal matching estimate (explicitly labeled as **not** an ATS score).
- **Evidence-Based Resume Builder & Styled PDF Generator:** Toolbar to insert sections (`Summary`, `Skills`, `Projects`, `Education`, `Experience`, `Certifications`), live word counter, filterable evidence verification (`verified` / `review` / `unsupported`), approval gate, and ReportLab PDF generation with clean typography, navy headings, and subtle dividers.
- **Unique Resume Link Tracking Hub:** Dedicated `/tracking` dashboard across all applications, cryptographically secure SHA-256-hashed link tokens, expiry dates, manual revocation, copy-to-clipboard buttons, public recruiter view (`/r/<token>`), and honest bot/visit labeling.
- **Job Application Manager & Snapshots:** Search & status filters, editable details before applying, and immutable **Application Snapshots** frozen automatically when status is set to `Applied`.

---

## Setup (Windows PowerShell, inside `M:\ResumeIQ`)

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))" | Set-Content -Encoding ascii .env
```

*(Optional)* To enable one-click private GitHub re-sync without pasting a token each time, add this line to your local `.env` file (never commit `.env`):
```env
GITHUB_TOKEN=your_read_only_fine_grained_token
```

## Run

```powershell
.\venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000`. Stop with `Ctrl+C`. Database tables and indexes are created safely on startup (`CREATE TABLE IF NOT EXISTS`).

## Test

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

---

## Known Limitations

- A snapshot is taken only when you choose the status **Applied**.
- Localhost tracking links work only on your computer; external recruiters need a public HTTPS deployment (set `HTTPS=1` in production).
- Bot detection uses documented user-agent rules and is imperfect. A visit confirms a request reached ResumeIQ, not that a human read the resume.
- Scanned image-only PDFs are saved safely with a notice; OCR is not implemented.
- Skill matching uses a fixed rule-based list and cannot verify numeric achievements automatically.
- No password reset email flow or Ollama AI integration is included (core features work 100% without AI or paid APIs).

## Push to GitHub

Create an empty repository on GitHub, then run in PowerShell inside `M:\ResumeIQ`:

```powershell
git init
git add .
git commit -m "ResumeIQ complete MVP"
git branch -M main
git remote add origin YOUR_REPO_URL
git push -u origin main
```
