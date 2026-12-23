<div align="center">

<img src="docs/assets/hero.svg" alt="ResumeIQ — Evidence-First Resume Intelligence and Application Tracking Platform" width="100%" />

<br />

[![Python](https://img.shields.io/badge/Python-3.11+-111622?style=for-the-badge&logo=python&logoColor=60a5fa)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-1f3a5f?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/SQLite-Local%20DB-0f6d5c?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/Unit%20Tests-20%2F20%20Passing-0f6d5c?style=for-the-badge&logo=pytest&logoColor=white)](#-testing)
[![Cost](https://img.shields.io/badge/Budget-%E2%82%B90%20Local--First-1f3a5f?style=for-the-badge)](#-quick-start-windows-powershell)

<br />

**[Overview](#-why-resumeiq)** &nbsp;·&nbsp;
**[Workflow](#-how-it-works)** &nbsp;·&nbsp;
**[Features](#-core-features)** &nbsp;·&nbsp;
**[Templates](#-4-built-in-ats-resume-templates)** &nbsp;·&nbsp;
**[Architecture](#-architecture)** &nbsp;·&nbsp;
**[Quick Start](#-quick-start-windows-powershell)** &nbsp;·&nbsp;
**[Interview Q&A](#-interview-ready-qa)**

</div>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 🎯 Why ResumeIQ?

Most resume tools invent fake ATS scores, overwrite your original file, or hallucinate bullet points you never built. **ResumeIQ** is an **evidence-first, local-first web application** built with Python Flask and SQLite that answers five honest questions:

| # | Question | How ResumeIQ Answers It |
|:-:|:---|:---|
| **1** | Is my resume suitable for this job? | Compares job descriptions against your resume, confirmed skills, GitHub repos & certifications into 4 honest buckets. |
| **2** | Which actual skills & projects support this role? | Links every draft claim back to its source (`verified`, `review`, or `unsupported`) before PDF approval. |
| **3** | What should I improve before applying? | Runs a 6-point GitHub README readiness audit and highlights missing or unconfirmed skills. |
| **4** | Which resume version did I send to each company? | Freezes an immutable **Application Snapshot** (PDF copy + JD + skills + projects) when marked `Applied`. |
| **5** | Has someone visited or downloaded my shared link? | Logs requests on cryptographically hashed unique links (`/r/<token>`) with transparent bot flagging. |

<img src="docs/assets/divider.svg" width="100%" alt="" />

## ⚡ How It Works

<div align="center">
  <img src="docs/assets/pipeline.svg" alt="ResumeIQ End-to-End Evidence Pipeline" width="100%" />
</div>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## ✨ Core Features

| Module | What It Does | Status |
|:---|:---|:---:|
| **Authentication & Security** | Register, login, logout, Werkzeug password hashing, HttpOnly/SameSite sessions, Flask-WTF CSRF protection, strict user-ownership checks on every query. | ✅ |
| **Interactive Dashboard** | Real SQLite KPIs, **Chart.js** visualizations (shown only when real data exists), recent activity feeds, and GitHub connection status. | ✅ |
| **Resume & Profile Manager** | Upload PDFs (max 5 MB, `%PDF-` signature validation), never overwrite originals, SHA-256 checksums, PyMuPDF text extraction, confirmed skills & certifications. | ✅ |
| **Smart Resume Cleaner** | Strips broken FontAwesome PDF icon glyphs (`Ó`, `R`, `°`, `‡`, `W \|`), fixes split accents (`caf´e` → `café`), and keeps your exact uploaded resume as the default draft. | ✅ |
| **GitHub Integration** | Sync via **Public Username** (zero token needed) or **Personal Access Token** (public + private repos; never saved in SQLite). Supports optional `.env` `GITHUB_TOKEN`, language chips, search/filter, and 6-point readiness progress bars. | ✅ |
| **Job Description Analyzer** | Dedicated `/job-analysis` tool extracting role title, required/preferred skills, technologies, responsibilities, experience, and a transparent internal matching estimate (explicitly **not** an ATS score). | ✅ |
| **Evidence-Based Builder** | 4 built-in ATS templates, **live PDF preview iframe**, section toolbar, Auto-format, one-click Add GitHub / Add Certs, filterable evidence checks, and approval gate. | ✅ |
| **Unique Link Tracking Hub** | Dedicated `/tracking` dashboard, SHA-256-hashed random tokens, expiry dates, manual revocation, copy-to-clipboard buttons, public recruiter view (`/r/<token>`), and honest bot/visit labels. | ✅ |
| **Applications & Snapshots** | Search & status filter (`Interested` → `Offer` / `Rejected`), editable notes, and immutable PDF/JD/skill snapshots frozen when marked `Applied`. | ✅ |
| **Offline SVG Icon Library** | 60 crisp inline SVG icons bundled locally in `static/js/icons.js` — instant render, zero CDN dependency, 100% consistent stroke alignment. | ✅ |

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 📄 4 Built-In ATS Resume Templates

Every draft includes a **template gallery switcher** and a **live PDF preview** rendered server-side by **ReportLab** (`modules/resume_templates.py`):

<details open>
<summary><b>Click to compare all 4 templates</b></summary>

<br />

| Template | Style Basis | Key Visual Features | Best For |
|:---|:---|:---|:---|
| **`classic_serif`** *(Default)* | Classic Academic / **Jake's Resume** (LaTeX) | Centered serif name, bold full-width rules, right-aligned dates, italic subtitles, 3-column Skills bullet grid, underlined project headers | BCA / CS students, campus placements, software roles |
| **`harvard_ats`** | **Harvard OCS** Classic | Centered Times-Roman layout, generous whitespace, strict monochrome hierarchy | Maximum ATS parser compatibility |
| **`modern_slate`** | Modern Tech Sans | Left-aligned Obsidian Navy (`#111622`) header, Slate Sapphire (`#1F3A5F`) section rules, crisp Helvetica typography | Startups, product & web development roles |
| **`minimal_compact`** | Compact One-Page Developer | Tight `0.45 in` margins and balanced font scale | Dense project portfolios that must fit on 1 page |

</details>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 🏗 Architecture

```mermaid
flowchart LR
    U[Browser / User] -->|CSRF + Session| APP[Flask App Factory\napp.py]
    APP --> AUTH[auth.py\nAuth & Ownership]
    APP --> RES[resumes.py\nUpload, Cleaner & Builder]
    APP --> TPL[resume_templates.py\n4 ReportLab ATS PDFs]
    APP --> GH[github.py\nPublic / PAT Sync]
    APP --> JD[job_analyzer.py\n4-Bucket Skill Match]
    APP --> APPS[applications.py\nSnapshots & Links]

    AUTH & RES & GH & JD & APPS --> DB[(SQLite DB\ndatabase/resumeiq.db)]
    RES & TPL --> FS[Private Uploads\noriginal / generated / snapshots]
    GH --> API[GitHub REST API]
    REC[Recruiter Browser] -->|Random Token /r/token| APPS
```

<details>
<summary><b>📂 Expand Project Folder Structure</b></summary>

```text
ResumeIQ/
├── app.py                        # Flask app factory, dashboard route & Chart.js data
├── config.py                     # Env config, secure cookie flags, auto-reload
├── requirements.txt              # Free, lightweight Python dependencies
├── database/
│   ├── db.py                     # SQLite connection helper + safe additive migrations
│   ├── schema.sql                # 11 tables + indexes (CREATE TABLE IF NOT EXISTS)
│   └── resumeiq.db               # Local SQLite database (auto-created, gitignored)
├── modules/
│   ├── auth.py                   # Register, login, logout, hashing, login_required
│   ├── common.py                 # Skill list, owned() guard, confirmed skills, certs
│   ├── resumes.py                # Upload, extract, draft, approve, live PDF preview
│   ├── resume_templates.py       # PDF glyph cleaner + 4 ReportLab ATS templates
│   ├── github.py                 # Public username & PAT sync + 6-point readiness check
│   ├── job_analyzer.py           # Rule-based JD extractor & 4-category gap report
│   └── applications.py           # CRUD, snapshots, tracking links, public viewer
├── templates/                    # Clean Jinja2 templates (Obsidian + Alabaster UI)
├── static/
│   ├── css/style.css             # Editorial design system (zero AI-slop gradients)
│   └── js/
│       ├── icons.js              # 60 local inline SVG icons (zero CDN dependency)
│       └── main.js               # Clipboard copy, tabs, filters, word counter
├── docs/assets/                  # Animated SVGs used by this README
└── tests/
    ├── test_auth.py              # Auth, hashing, CSRF tests
    ├── test_flow.py              # Upload, approval gate, snapshot, links, isolation
    ├── test_github.py            # GitHub sync failure preservation & readiness
    └── test_enhancements.py      # Cleaner, 4 templates, JD analyzer, certs, tracking
```

</details>

<details>
<summary><b>🗄 Expand Database Schema (11 Tables)</b></summary>

| Table | Purpose |
|:---|:---|
| `users` | Account credentials (`password_hash` via Werkzeug) |
| `profile` | User-confirmed skills string |
| `resumes` | Uploaded original PDF metadata, SHA-256 checksum & extracted text |
| `versions` | Editable drafts & locked approved resumes (`template`, `stored`, `sha256`) |
| `version_projects` | GitHub repositories linked to a resume version |
| `certifications` | User-saved certifications (title, issuer, year, URL) |
| `github_connections` | Non-sensitive GitHub metadata (username, avatar, auth mode, last sync — **never tokens**) |
| `repos` | Synced GitHub repositories, languages, README & selection state |
| `applications` | Job entries, status, notes, linked approved version & immutable JSON snapshot |
| `links` | Unique tracking links (only `token_hash` SHA-256 stored — never plaintext tokens) |
| `events` | Recorded visit/download requests (`type`, `automated`, timestamp — **no IP or identity stored**) |

</details>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 🚀 Quick Start (Windows PowerShell)

<details open>
<summary><b>Step-by-step local setup (₹0, no Docker or paid APIs)</b></summary>

```powershell
# 1. Create and activate virtual environment
py -m venv venv

# 2. Install dependencies
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Generate a secret key once (do not re-run unless rotating sessions)
.\venv\Scripts\python.exe -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))" | Set-Content -Encoding ascii .env

# 4. Run the application
.\venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:5000** in your browser. Press `Ctrl + C` to stop.

*(Optional)* For one-click private GitHub re-sync without pasting a token each time, add this line to your gitignored `.env`:
```env
GITHUB_TOKEN=your_read_only_fine_grained_token
```

</details>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 🧪 Testing

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

**Latest run result:** `Ran 20 tests in 6.733s — OK` (zero warnings).

<details>
<summary><b>See what is covered by the 20 automated tests</b></summary>

- **Authentication & CSRF:** hashed passwords, duplicate email case-insensitivity, short password rejection, invalid login, protected dashboard, CSRF blocking POST without token.
- **Resume Safety & Builder:** bad PDF upload rejection, unsupported skill blocking approval, clean PDF glyph extraction, all 4 ReportLab PDF templates, live `/preview.pdf` streaming, certifications CRUD & optional draft append.
- **GitHub Integration:** public username sync, profile metadata persistence, disconnect preserving saved repos, API failure preserving existing selections, token never leaked into HTML, complete README passing all 6 checks.
- **Job Analyzer & Tracking:** 4-bucket skill categorization, required/preferred extraction, transparent matching formula, unique links isolated per application, snapshot immutability after status changes, link revocation returning `404`, strict cross-user `404` access denial.

</details>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 🛡 Security & Honest Limitations

<details>
<summary><b>Security controls built in</b></summary>

- Passwords hashed with `werkzeug.security.generate_password_hash` — never stored in plain text.
- Parameterized SQLite queries everywhere (zero string-interpolated user values).
- Global CSRF protection via `Flask-WTF`.
- `owned(table, row_id)` helper enforces strict per-user data isolation on every read/write/download.
- Uploaded files stored under random hex filenames outside public static folders and served only through authenticated routes.
- Public tracking links use `secrets.token_urlsafe(24)` and store **only the SHA-256 hash** in SQLite.
- GitHub Personal Access Tokens are never stored in SQLite, URLs, frontend HTML, or logs.

</details>

<details>
<summary><b>Honest tracking & technical limitations</b></summary>

- A recorded link visit confirms only that an HTTP request reached `/r/<token>` — **not** that a human recruiter read your resume.
- Automated email scanners, link previews, and bots are flagged using documented user-agent rules (`BOTS` regex, `HEAD`, `Sec-Purpose: prefetch`); filtering is intentionally described as imperfect.
- ResumeIQ does **not** store visitor IP addresses, device fingerprints, or recruiter identities in its tracking table.
- Localhost (`127.0.0.1:5000`) links work only on your own computer; external recruiters require a public HTTPS deployment with `HTTPS=1`.
- Scanned image-only PDFs are saved safely with an honest notice (OCR is a planned future feature).
- Skill matching uses a transparent rule-based list (`modules/common.py`) and is explicitly labeled as an **internal matching estimate**, never a real ATS score.

</details>

<img src="docs/assets/divider.svg" width="100%" alt="" />

## 🎤 Interview-Ready Q&A

<details>
<summary><b>Click to expand common technical interview questions & answers</b></summary>

**Q1: How do you prevent one user from viewing another user's resumes or applications?**  
Every protected route uses `@login_required` and fetches records via `owned(table, row_id)` in `modules/common.py`, which always filters `WHERE id=? AND user_id=?` using the server-side session user ID and aborts with `404` otherwise.

**Q2: Why store only `SHA-256` hashes of public tracking link tokens?**  
If the SQLite database were ever leaked, attackers could not reconstruct valid recruiter sharing URLs from the hashes. The plaintext token is generated with `secrets.token_urlsafe(24)` and shown only once on creation.

**Q3: How does the Application Snapshot stay immutable?**  
When status is changed to `Applied`, `modules/applications.py` copies the approved generated PDF into `uploads/snapshots/` under a new random filename and freezes the exact JD, resume content, linked projects, and skill comparison as JSON inside `applications.snapshot`. Subsequent edits to base resumes or notes never overwrite it.

**Q4: Why did you choose rule-based matching instead of an LLM API?**  
Zero cost, deterministic explainability, and privacy. Every skill match and evidence label (`verified`, `review`, `unsupported`) can be traced directly to source text or GitHub metadata without hallucinating metrics or paying for API tokens.

**Q5: How do you push this project to GitHub safely?**  
```powershell
git init
git add .
git commit -m "Initial ResumeIQ release with animated README"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/ResumeIQ.git
git push -u origin main
```
*(Ensure `.env`, `venv/`, `uploads/`, and `database/resumeiq.db` stay in `.gitignore`.)*

</details>

<br />

<img src="docs/assets/footer.svg" alt="ResumeIQ — Evidence First. Zero Fake Metrics." width="100%" />
