import io
import os
import tempfile
import unittest
from unittest.mock import patch

import pymupdf

from app import create_app
from database.db import get_db
from modules.job_analyzer import analyze_jd
from modules.resumes import make_pdf

REPO = ("asha/shop", "shop", "Inventory app", "Python, Flask", "https://github.com/asha/shop", "Uses Docker", "2026-12-01", 0)


class EnhancementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test",
            "WTF_CSRF_ENABLED": False,
            "DATABASE": os.path.join(self.tmp.name, "t.db"),
            "UPLOAD_DIR": self.tmp.name,
        })
        self.client = self.app.test_client()
        self.client.post("/register", data={"name": "Asha", "email": "a@example.com", "password": "password123"})
        self.client.post("/login", data={"email": "a@example.com", "password": "password123"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_job_analyzer_extracts_all_categories(self):
        jd = """
        Role: Junior Python Developer
        Experience: 0-2 years

        Requirements
        - Python, Flask, SQL, AWS

        Preferred
        - Docker

        Responsibilities
        - Build and maintain REST API endpoints for web apps.
        """
        repos = [{"languages": "Python", "description": "Web app", "readme": "Uses Docker for setup"}]
        certs = [{"title": "Flask Bootcamp", "issuer": "Udemy"}]
        res = analyze_jd(jd, resume_text="Python project", confirmed_text="SQL", repos=repos, certs=certs)
        self.assertEqual(res["title"], "Junior Python Developer")
        self.assertIn("Python", res["supported"])
        self.assertIn("Flask", res["supported"])
        self.assertIn("SQL", res["mentioned_not_demo"])
        self.assertIn("Docker", res["needs_confirmation"])
        self.assertIn("AWS", res["missing"])
        self.assertIn("Docker", res["preferred_skills"])
        self.assertTrue(res["responsibilities"])
        self.assertTrue(res["experience"])
        self.assertIsNotNone(res["estimate_pct"])

    def test_job_analysis_page_post(self):
        resp = self.client.post("/job-analysis", data={"company": "Acme", "jd": "Python and SQL required"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Internal matching estimate", resp.data)
        self.assertIn(b"not an ATS score", resp.data)

    def test_certifications_crud_and_draft(self):
        self.client.post("/certifications", data={"title": "CS50 Python", "issuer": "HarvardX", "year": "2026"})
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM certifications").fetchone()[0], 1)
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Built a Python app")
        self.client.post("/resumes", data={"pdf": (io.BytesIO(doc.tobytes()), "cv.pdf")})
        # Default draft matches uploaded resume verbatim without forcing extra sections
        draft_resp = self.client.post("/resumes/1/draft", follow_redirects=True)
        self.assertIn(b"Built a Python app", draft_resp.data)
        self.assertNotIn(b"CS50 Python", draft_resp.data)
        # Clicking Add Certs appends saved certifications
        append_resp = self.client.post("/versions/1", data={
            "title": "v1", "content": "Built a Python app", "template": "classic_serif", "append_certs": "1"
        }, follow_redirects=True)
        self.assertIn(b"CS50 Python", append_resp.data)
        self.assertIn(b"# CERTIFICATIONS", append_resp.data)
        # Live PDF preview route returns valid PDF
        prev = self.client.get("/versions/1/preview.pdf")
        self.assertEqual(prev.status_code, 200)
        self.assertTrue(prev.data.startswith(b"%PDF-"))
        self.client.post("/certifications/1/delete")
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM certifications").fetchone()[0], 0)

    def test_resume_details_and_tracking_pages(self):
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Python Flask SQL developer")
        self.client.post("/resumes", data={"pdf": (io.BytesIO(doc.tobytes()), "cv.pdf")})
        detail = self.client.get("/resumes/1")
        self.assertEqual(detail.status_code, 200)
        self.assertIn(b"Python", detail.data)
        tracking = self.client.get("/tracking")
        self.assertEqual(tracking.status_code, 200)
        self.assertIn(b"Honest tracking notice", tracking.data)

    def test_public_github_sync_and_disconnect(self):
        profile = {"username": "asha", "display_name": "Asha Dev", "avatar_url": ""}
        with patch("modules.github.fetch_public_repos", return_value=[REPO]), \
             patch("modules.github.fetch_profile", return_value=profile):
            page = self.client.post("/github", data={"mode": "public", "username": "asha"}, follow_redirects=True)
        self.assertIn(b"Synced 1 repositories", page.data)
        self.assertIn(b"@asha", page.data)
        self.assertIn(b"shop", page.data)
        disc = self.client.post("/github/disconnect", follow_redirects=True)
        self.assertIn(b"disconnected", disc.data)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM github_connections").fetchone()[0], 0)
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM repos").fetchone()[0], 1)

    def test_styled_pdf_generation(self):
        from modules.resume_templates import TEMPLATES, extract_clean_resume
        raw = (
            "Mudit Bhardwaj\nGreater Noida\nÓ +91-7017392215\nR mudit@example.com\n"
            "° Linkedin\n\x87 Github\nEDUCATION\nNIU\n2024 – 2027\nBCA\nGreater Noida\n"
            "PROJECTS\nCafe App W | Python, SQLite\n2024\n• Built daily caf´e billing.\n"
        )
        cleaned = extract_clean_resume(raw)
        self.assertNotIn("Ó", cleaned)
        self.assertNotIn("W |", cleaned)
        self.assertIn("café", cleaned)
        self.assertIn("# EDUCATION", cleaned)
        self.assertIn("NIU || 2024 – 2027", cleaned)
        for tid in TEMPLATES:
            out = os.path.join(self.tmp.name, f"{tid}.pdf")
            make_pdf(cleaned, out, template=tid)
            with open(out, "rb") as f:
                self.assertTrue(f.read().startswith(b"%PDF-"))
            with pymupdf.open(out) as doc:
                text = "\n".join(p.get_text() for p in doc)
            self.assertIn("Mudit Bhardwaj", text)
            self.assertIn("Python", text)


if __name__ == "__main__":
    unittest.main()
