"""Use LIVE_DOCKER=1 for real builds on the local Docker host."""

import io, os, tempfile, threading, unittest, zipfile, secrets, time
from pathlib import Path
from urllib.parse import urlsplit
from flask import Flask
from werkzeug.serving import make_server
import app as mc
from runtime import unpack, Engine


class Simulator:
    """Test fixture only. Never execute submitted code."""

    demo = True

    def __init__(self):
        self.servers = {}

    def build(self, a, stream):
        if stream:
            with tempfile.TemporaryDirectory() as tmp:
                unpack(stream, Path(tmp))
                if "invalid dependency" in Path(tmp, "requirements.txt").read_text():
                    raise ValueError(
                        "Invalid requirement in requirements.txt (test fixture)"
                    )
        return "Simulated build complete"

    def launch(self, a, env):
        cid = secrets.token_hex(32)
        site = Flask(cid)

        @site.get("/")
        def reply():
            return env.get("APP_MESSAGE", "Hello from MiniCloud") + " " + cid[:12]

        server = make_server("127.0.0.1", 0, site)
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        ).start()
        self.servers[cid] = server
        return cid, server.server_port

    def remove(self, cid):
        server = self.servers.pop(cid)
        server.shutdown()
        server.server_close()

    def sample(self, cid):
        return 32 * 2**20

    def logs(self, cid):
        return "Simulated instance ready"

    def cleanup(self, a):
        pass


class Project(unittest.TestCase):
    def setUp(self):
        mc.setup(
            Engine() if os.getenv("LIVE_DOCKER") == "1" else Simulator(), ":memory:"
        )
        self.c = mc.portal.test_client()
        self.p = mc.proxy.test_client()
        self.a = self.register("alpha")
        self.b = self.register("bravo")

    def tearDown(self):
        for item in self.c.get("/api/apps", headers=self.a).json["apps"]:
            r = self.c.delete("/api/apps/" + str(item["id"]), headers=self.a)
            self.assertEqual(r.status_code, 200)
        mc.db.close()

    def register(self, name):
        r = self.c.post(
            "/api/register", json={"name": name, "password": secrets.token_hex(10)}
        )
        return {"Authorization": "Bearer " + r.json["token"]}

    def deploy(self, name, mode="web"):
        data = {"name": name, "mode": mode}
        if mode != "shell":
            data["file"] = (
                io.BytesIO(Path("samples", name + ".zip").read_bytes()),
                "sample.zip",
            )
        return self.c.post("/api/apps", headers=self.a, data=data)

    def test_keys(self):
        self.assertEqual(self.c.get("/api/apps").status_code, 401)
        key = self.c.post("/api/key", headers=self.a).json["key"]
        header = {"Authorization": "Bearer " + key}
        self.assertEqual(self.c.get("/api/apps", headers=header).status_code, 200)
        self.c.delete("/api/key", headers=self.a)
        self.assertEqual(self.c.get("/api/apps", headers=header).status_code, 401)

    def test_bad_zip(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as f:
            f.writestr("../outside", "x")
        with tempfile.TemporaryDirectory() as t, self.assertRaises(ValueError):
            unpack(data, Path(t))

    def test_build_error(self):
        r = self.deploy("broken")
        self.assertEqual(r.status_code, 422)
        self.assertIn("invalid", r.json["logs"].lower())

    def test_service(self):
        r = self.deploy("hello")
        self.assertEqual(r.status_code, 201, r.json)
        path = "/api/apps/" + str(r.json["id"])
        url = urlsplit(r.json["url"]).path
        self.assertFalse(self.c.get("/api/apps", headers=self.b).json["apps"])
        for op in ("", "/logs"):
            self.assertEqual(self.c.get(path + op, headers=self.b).status_code, 404)
        self.assertEqual(self.c.post(path + "/stop", headers=self.b).status_code, 404)
        self.assertEqual(self.c.delete(path, headers=self.b).status_code, 404)

        def act(name, data=None):
            return self.c.post(path + "/" + name, headers=self.a, json=data)

        self.assertEqual(act("scale", {"count": 4}).status_code, 400)
        self.assertEqual(act("scale", {"count": 3}).status_code, 200)
        time.sleep(1)
        results = [self.p.get(url) for _ in range(6)]
        self.assertTrue(all(r.status_code == 200 for r in results))
        ids = [r.headers["X-Instance"] for r in results]
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(ids[:3], ids[3:])
        self.assertEqual(len(act("scale", {"count": 1}).json["containers"]), 1)
        act("env", {"APP_MESSAGE": "Reconfigured"})
        time.sleep(1)
        self.assertIn(b"Reconfigured", self.p.get(url).data)
        stream = self.c.get(path + "/logs?follow=1", headers=self.a)
        self.assertIn(b"Instance", next(iter(stream.response)))
        stream.close()
        stopped = act("stop").json
        self.assertGreater(stopped["cost"], 0)
        self.assertAlmostEqual(
            stopped["cost"], 2 * stopped["hours"] + stopped["gib_hours"]
        )
        self.assertEqual(self.p.get(url).status_code, 503)
        self.assertEqual(self.c.get(path, headers=self.a).json["cost"], stopped["cost"])
        self.assertEqual(act("start").json["status"], "running")
        self.assertEqual(act("restart").json["status"], "running")
        self.c.delete(path, headers=self.a)
        self.assertTrue(
            self.c.get("/api/apps", headers=self.a).json["bill"][0]["deleted"]
        )

    def test_shell(self):
        r = self.deploy("linux", "shell")
        self.assertEqual(r.status_code, 201, r.json)
        if not getattr(mc.driver, "demo", False):
            c = mc.driver.client.containers.get(r.json["containers"][0])
            self.assertEqual(
                c.exec_run(["bash", "-c", "id -u"]).output.strip(), b"10001"
            )
            self.assertEqual(c.attrs["HostConfig"]["Memory"], 256 * 2**20)
            self.assertEqual(c.attrs["HostConfig"]["NanoCpus"], 500000000)

    @unittest.skipUnless(os.getenv("LIVE_DOCKER") == "1", "Docker volume integration")
    def test_volume(self):
        r = self.deploy("notes", "data")
        self.assertEqual(r.status_code, 201, r.json)
        url = urlsplit(r.json["url"]).path
        time.sleep(1)
        self.assertEqual(
            self.p.post(url, data={"body": "Remember this"}).status_code, 303
        )
        self.c.post("/api/apps/1/restart", headers=self.a)
        time.sleep(1)
        self.assertIn(b"Remember this", self.p.get(url).data)

    def test_notes(self):
        from samples.notes.app import app

        with tempfile.TemporaryDirectory() as t:
            os.environ["NOTES_DB"] = t + "/notes.db"
            c = app.test_client()
            c.post("/", data={"body": "First"})
            self.assertIn(b"First", c.get("/").data)
            c.post("/", data={"body": "Second", "id": 1})
            self.assertIn(b"Second", c.get("/").data)
            c.post("/", data={"delete": "", "id": 1})
            self.assertNotIn(b"Second", c.get("/").data)
            del os.environ["NOTES_DB"]


if __name__ == "__main__":
    unittest.main()
