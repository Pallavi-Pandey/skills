import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import create_app


class TodoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(os.path.join(self.tmp.name, "t.db"))
        self.client = self.sign_in("alice")

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, client, url, **data):
        client.get("/login")  # makes sure a CSRF token exists
        with client.session_transaction() as s:
            data["csrf"] = s["csrf"]
        return client.post(url, data=data)

    def sign_in(self, name):
        client = self.app.test_client()
        self.post(client, "/register", username=name, password="password123")
        self.post(client, "/login", username=name, password="password123")
        return client

    def add(self, title="Write report", due=""):
        return self.post(self.client, "/add", title=title, priority="High", due=due)

    def page(self, query=""):
        return self.client.get("/" + query).get_data(as_text=True)

    def test_add(self):
        self.assertEqual(self.add().status_code, 302)
        self.assertIn("Write report", self.page())

    def test_bad_input_rejected(self):
        self.assertEqual(self.add(title="   ").status_code, 400)
        self.assertEqual(self.add(due="tomorrow").status_code, 400)

    def test_toggle_and_filter(self):
        self.add()
        self.post(self.client, "/toggle/1")
        self.assertIn("Write report", self.page("?show=done"))
        self.assertNotIn("Write report", self.page("?show=pending"))

    def test_edit_and_delete(self):
        self.add()
        self.post(self.client, "/edit/1", title="Record demo", priority="Low", due="")
        self.assertIn("Record demo", self.page())
        self.post(self.client, "/delete/1")
        self.assertIn("No tasks here.", self.page())

    def test_login_required(self):
        response = self.app.test_client().get("/")
        self.assertEqual(response.headers["Location"], "/login")

    def test_users_are_isolated(self):
        self.add()
        bob = self.sign_in("bob")
        self.assertNotIn("Write report", bob.get("/").get_data(as_text=True))
        self.assertEqual(self.post(bob, "/delete/1").status_code, 404)

    def test_csrf_required(self):
        self.assertEqual(self.client.post("/add", data={"title": "x"}).status_code, 400)

    def test_login_limit(self):
        client = self.app.test_client()
        codes = [self.post(client, "/login", username="alice", password="wrong").status_code
                 for _ in range(6)]
        self.assertEqual(codes, [200] * 5 + [429])

    def test_password_is_hashed_and_headers_set(self):
        with open(self.app.config["DB_PATH"], "rb") as f:
            self.assertNotIn(b"password123", f.read())
        self.assertEqual(self.client.get("/").headers["X-Frame-Options"], "DENY")


if __name__ == "__main__":
    unittest.main()
