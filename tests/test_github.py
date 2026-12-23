import unittest
from unittest.mock import patch
import requests
from database.db import get_db
from modules.github import readiness
from tests import test_auth as base

REPO = ("asha/shop", "shop", "Inventory app", "Python", "https://github.com/asha/shop", "", "2026-12-01", 0)

class GitHubTests(unittest.TestCase):
    tearDown = base.AuthTests.tearDown
    register = base.AuthTests.register
    login = base.AuthTests.login

    def setUp(self):
        base.AuthTests.setUp(self)
        self.register(); self.login()

    def sync(self, **mock):
        with patch("modules.github.fetch_repos", **mock):
            return self.client.post("/github", data={"token": "secret-token"}, follow_redirects=True)

    def test_sync_keeps_selection_and_failure_keeps_data(self):
        self.assertIn(b"Add a README", self.sync(return_value=[REPO]).data)
        self.client.post("/github/select", data={"repo": "1"})
        self.sync(return_value=[REPO])
        page = self.sync(side_effect=requests.ConnectionError())
        self.assertIn(b"Could not reach GitHub", page.data)
        self.assertNotIn(b"secret-token", page.data)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT selected FROM repos").fetchone()[0], 1)

    def test_readiness_passes_complete_readme(self):
        readme = "## Setup\nRun with Python. ![screenshot](a.png) " + "details " * 50
        self.assertEqual(readiness({"description": "x", "readme": readme}), [])
