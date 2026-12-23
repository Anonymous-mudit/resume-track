import os, tempfile, unittest
from app import create_app
from database.db import get_db

class AuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "test", "WTF_CSRF_ENABLED": False,
                               "DATABASE": os.path.join(self.tmp.name, "t.db")})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def register(self, email="a@example.com", password="password123"):
        return self.client.post("/register", data={"name": "Asha", "email": email, "password": password})

    def login(self, password="password123"):
        return self.client.post("/login", data={"email": "a@example.com", "password": password})

    def test_password_is_hashed(self):
        self.register()
        with self.app.app_context():
            stored = get_db().execute("SELECT password_hash FROM users").fetchone()[0]
        self.assertNotIn("password123", stored)

    def test_login_and_logout(self):
        self.register()
        self.assertEqual(self.login().location, "/dashboard")
        self.assertIn(b"Asha", self.client.get("/dashboard").data)
        self.client.post("/logout")
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_invalid_login(self):
        self.register()
        self.assertIn(b"Incorrect email or password", self.login("wrongpass1").data)

    def test_duplicate_email_ignores_case(self):
        self.register()
        self.assertIn(b"already registered", self.register("A@Example.com").data)

    def test_short_password_rejected(self):
        self.assertIn(b"at least 8", self.register(password="short").data)

    def test_dashboard_is_protected(self):
        self.assertEqual(self.client.get("/dashboard").location, "/login")

    def test_csrf_blocks_post_without_token(self):
        self.app.config["WTF_CSRF_ENABLED"] = True
        self.assertEqual(self.register().status_code, 400)

if __name__ == "__main__":
    unittest.main()
