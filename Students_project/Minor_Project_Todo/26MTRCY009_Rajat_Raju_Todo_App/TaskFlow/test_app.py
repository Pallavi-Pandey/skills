import os, tempfile, unittest, sqlite3, re
from datetime import timedelta
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ["APP_DB"] = str(Path(tmp.name) / "initial.db")
from app import create_app, today


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "db"
        self.c = create_app(self.path).test_client()
        self.token = re.search(
            'name="csrf" value="([^"]+)"', self.c.get("/?new=1").text
        )[1]

    def post(self, action, **fields):
        return self.c.post(
            "/",
            data={
                "csrf": self.token,
                "action": action,
                "id": 1,
                "revision": 1,
                **fields,
            },
        )

    def rows(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        result = db.execute("SELECT * FROM task ORDER BY id").fetchall()
        db.close()
        return result

    def test_crud(self):
        self.post("create", title="Initial")
        self.assertEqual(self.c.get("/?edit=1").status_code, 200)
        self.post("edit", title="Updated")
        self.assertIn("Updated", create_app(self.path).test_client().get("/").text)
        self.post("trash", revision=2)
        self.assertNotIn("Updated", self.c.get("/").text)
        self.assertIn("Updated", self.c.get("/?view=Trash").text)
        self.post("restore", revision=3)
        self.post("trash", revision=4)
        self.assertEqual(self.post("purge", revision=5).status_code, 400)
        self.post("purge", revision=5, confirm="yes")
        self.assertFalse(self.rows())

    def test_stale_edit(self):
        self.post("create", title="Original")
        self.post("In progress")
        self.assertEqual(self.post("edit", title="Stale").status_code, 409)
        self.assertEqual(self.rows()[0]["state"], "In progress")

    def test_repeat(self):
        self.post("create", title="Weekly", cadence=7, due=today() - timedelta(days=9))
        self.post("Done")
        self.post("To do", revision=2)
        self.post("Done", revision=3)
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["due"], str(today() + timedelta(days=5)))

    def test_checks(self):
        self.post(
            "create", title="Daily", checks="first\n[x] second", cadence=1, due=today()
        )
        self.assertEqual(self.post("Done").status_code, 400)
        self.post("check", index=0)
        self.post("Done", revision=2)
        self.assertEqual(
            self.rows()[1]["checklist"], '[["first", false], ["second", false]]'
        )

    def test_validation(self):
        for fields in [
            dict(title=" "),
            dict(title="T", due="2026-02-30"),
            dict(title="T", cadence=7),
            dict(title="T", priority="X"),
        ]:
            self.assertEqual(self.post("create", **fields).status_code, 400)
        self.assertEqual(len(self.rows()), 0)

    def test_filters(self):
        self.post(
            "create",
            title="Study",
            due=today(),
            priority="High",
            project="Cloud",
            checks="AWS",
        )
        self.post("create", title="TomorrowTask", due=today() + timedelta(days=1))
        self.assertIn(
            "Study", self.c.get("/?view=Today&project=Cloud&q=aws&priority=High").text
        )
        self.assertNotIn("Study", self.c.get("/?view=Upcoming").text)
        self.assertIn("TomorrowTask", self.c.get("/?view=Upcoming").text)

    def test_export_and_escape(self):
        self.post("create", title="=3+4", notes="<b>Plain</b>")
        self.assertIn("&lt;b&gt;Plain", self.c.get("/").text)
        self.assertIn("'=3+4", self.c.get("/?export=1").text)

    def test_missing_token(self):
        self.assertEqual(
            self.c.post("/", data={"action": "create", "title": "X"}).status_code, 403
        )
        self.assertFalse(self.rows())
