import io, re, unittest
import pymupdf
from database.db import get_db
from tests import test_auth as base

class FlowTests(unittest.TestCase):
    tearDown = base.AuthTests.tearDown
    register = base.AuthTests.register
    login = base.AuthTests.login

    def setUp(self):
        base.AuthTests.setUp(self)
        self.app.config["UPLOAD_DIR"] = self.tmp.name
        self.register(); self.login()

    def approve(self):
        doc = pymupdf.open(); doc.new_page().insert_text((72, 72), "Built a Python project")
        self.client.post("/resumes", data={"pdf": (io.BytesIO(doc.tobytes()), "cv.pdf")})
        self.client.post("/resumes/1/draft")
        self.client.post("/versions/1", data={"title": "v1", "content": "Built a Python project", "approve": "1"})

    def apply(self, company):
        r = self.client.post("/applications", data={"company": company, "title": "Dev", "jd": "Python and Docker"})
        url = r.location
        self.client.post(url, data={"status": "Applied", "version_id": "1", "jd": "Python and Docker", "notes": ""})
        page = self.client.post(url + "/links", data={}, follow_redirects=True).get_data(as_text=True)
        return url, re.search(r"/r/[\w-]+", page).group()

    def count(self, sql):
        with self.app.app_context():
            return get_db().execute(sql).fetchone()[0]

    def test_bad_upload_rejected(self):
        self.client.post("/resumes", data={"pdf": (io.BytesIO(b"hello"), "x.pdf")})
        self.assertEqual(self.count("SELECT COUNT(*) FROM resumes"), 0)

    def test_unsupported_skill_blocks_approval(self):
        self.approve()
        self.client.post("/resumes/1/draft")
        self.client.post("/versions/2", data={"title": "x", "content": "Expert in Docker", "approve": "1", "reviewed": "on"})
        self.assertEqual(self.count("SELECT COUNT(*) FROM versions WHERE approved_at IS NOT NULL"), 1)

    def test_links_snapshot_and_revoke(self):
        self.approve()
        url_a, a = self.apply("A")
        _, b = self.apply("B")
        public = self.app.test_client()
        self.assertEqual(public.get(a).status_code, 200)
        public.get(a + "/download").close()
        self.assertEqual(self.count("SELECT COUNT(*) FROM events WHERE link_id=1"), 2)
        self.assertEqual(self.count("SELECT COUNT(*) FROM events WHERE link_id=2"), 0)
        self.client.post(url_a, data={"status": "Interview", "jd": "changed", "notes": ""})
        self.assertEqual(self.count("SELECT jd FROM applications WHERE id=1"), "Python and Docker")
        self.client.post("/links/1/revoke")
        self.assertEqual(public.get(a).status_code, 404)
        self.assertEqual(public.get("/r/wrong").status_code, 404)

    def test_other_user_cannot_access(self):
        self.approve()
        self.client.post("/logout")
        self.register("b@example.com")
        self.client.post("/login", data={"email": "b@example.com", "password": "password123"})
        self.assertEqual(self.client.get("/versions/1").status_code, 404)
        r = self.client.get("/resumes/1/download")
        self.assertEqual(r.status_code, 404)

    def test_pages_load(self):
        self.approve()
        self.client.post("/resumes/1/draft")
        url, _ = self.apply("A")
        for page in ("/dashboard", "/resumes", "/versions/1", "/versions/2", "/applications", url):
            self.assertEqual(self.client.get(page).status_code, 200, page)
