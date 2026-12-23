"""MiniCloud local teaching portal. Run one process only."""

import hashlib, json, os, re, secrets, sqlite3, threading, time
from pathlib import Path
from functools import wraps
import requests
from flask import Flask, request, g, abort, render_template, Response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
from werkzeug.serving import make_server
from runtime import Engine

root = Path(__file__).parent
portal = Flask(__name__)
proxy = Flask("router", static_folder=None)
portal.config.update(
    MAX_CONTENT_LENGTH=6 * 1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
)
proxy.config.update(
    MAX_CONTENT_LENGTH=2 * 1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
)
lock = threading.RLock()
turn = {}


def setup(engine, path):
    global db, driver
    driver = engine
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript((root / "schema.sql").read_text())
    sql(
        "UPDATE deployment SET status='failed', logs='Build interrupted' WHERE status='building'"
    )


def sql(query, *args):
    return db.execute(query, args)


def one(query, *args):
    return sql(query, *args).fetchone()


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def issue(uid, kind):
    token = secrets.token_urlsafe(32)
    sql(
        "INSERT INTO api_key VALUES(?,?,?,?)",
        digest(token),
        uid,
        kind,
        time.time() + (28800 if kind == "session" else 31536000),
    )
    return token


@portal.errorhandler(Exception)
def error(exc):
    if isinstance(exc, HTTPException):
        return {"error": exc.description}, exc.code
    portal.logger.exception("Operation failed")
    return {"error": "Operation failed. Check Docker and the portal terminal."}, 500


@portal.get("/")
def home():
    return render_template("index.html", demo=getattr(driver, "demo", False))


@portal.post("/api/<any(register,login):action>")
def account(action):
    data = request.get_json()
    name = data.get("name", "").strip().lower()
    password = data.get("password", "")
    if not re.fullmatch("[a-z0-9_-]{3,30}", name) or not 8 <= len(password) <= 128:
        abort(400, "Use a 3–30 character username and 8–128 character password.")
    with lock:
        if action == "register":
            try:
                sql(
                    "INSERT INTO tenant(name,password) VALUES(?,?)",
                    name,
                    generate_password_hash(password),
                )
            except sqlite3.IntegrityError:
                abort(409, "Name already registered.")
        user = one("SELECT * FROM tenant WHERE name=?", name)
        if not user or not check_password_hash(user["password"], password):
            abort(401, "Invalid login.")
        return {"token": issue(user["id"], "session")}


def auth(fn):
    @wraps(fn)
    def wrapper(*args, **kw):
        with lock:
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                abort(401)
            g.key = digest(header[7:])
            user = one(
                "SELECT tenant,kind FROM api_key WHERE hash=? AND expires>?",
                g.key,
                time.time(),
            )
            if not user:
                abort(401, "Sign in again.")
            g.uid, g.kind = user
            return fn(*args, **kw)

    return wrapper


@portal.post("/api/logout")
@auth
def logout():
    sql("DELETE FROM api_key WHERE hash=?", g.key)
    return {"ok": True}


@portal.route("/api/key", methods=["POST", "DELETE"])
@auth
def key():
    if g.kind != "session":
        abort(403)
    sql("DELETE FROM api_key WHERE tenant=? AND kind='api'", g.uid)
    return {"key": issue(g.uid, "api") if request.method == "POST" else None}


JOIN = "SELECT a.*,d.id AS dep,d.status,d.image FROM app a JOIN deployment d ON d.app=a.id "


def owned(id):
    a = one(JOIN + "WHERE a.id=? AND a.tenant=? AND deleted=0", id, g.uid)
    if not a:
        abort(404, "App unavailable.")
    return a


def live(a):
    return sql(
        "SELECT * FROM instance WHERE deployment=? AND ended IS NULL ORDER BY id",
        a["dep"],
    ).fetchall()


def describe(a):
    rows = live(a)
    usage = one(
        "SELECT coalesce(sum(seconds),0)/3600,coalesce(sum(byte_seconds),0)/3865470566400.0 FROM usage_record u JOIN instance i ON i.id=u.instance WHERE deployment=?",
        a["dep"],
    )
    return dict(
        id=a["id"],
        name=a["name"],
        mode=a["mode"],
        desired=a["desired"],
        status=(
            a["status"]
            if a["status"] != "ready"
            else ("running" if rows else "stopped")
        ),
        url=(
            "http://127.0.0.1:9000/" + a["token"] + "/"
            if rows and a["mode"] != "shell"
            else None
        ),
        containers=[i["cid"] for i in rows],
        mib=sum(i["memory"] for i in rows) / 2**20,
        hours=usage[0],
        gib_hours=usage[1],
        cost=2 * usage[0] + usage[1],
        variables=list(json.loads(a["env"])),
        deleted=bool(a["deleted"]),
    )


@portal.get("/api/apps")
@auth
def listing():
    rows = [
        describe(a)
        for a in sql(JOIN + "WHERE tenant=? ORDER BY a.id DESC", g.uid).fetchall()
    ]
    return dict(
        name=one("SELECT name FROM tenant WHERE id=?", g.uid)[0],
        apps=[r for r in rows if not r["deleted"]],
        bill=rows,
    )


def resize(a, n):
    current = live(a)
    for i in current[n:]:
        record(i, True)
    for _ in range(len(current), n):
        cid, port = driver.launch(a, json.loads(a["env"]))
        now = time.time()
        ident = sql(
            "INSERT INTO instance(deployment,cid,port,since,last) VALUES(?,?,?,?,?)",
            a["dep"],
            cid,
            port,
            now,
            now,
        ).lastrowid
        sql("INSERT INTO usage_record(instance) VALUES(?)", ident)


def record(i, stop=False):
    memory = driver.sample(i["cid"])
    ended = stop or memory is None
    if ended:
        driver.remove(i["cid"])
    now = time.time()
    elapsed = max(0, now - i["last"])
    memory = i["memory"] if memory is None else memory
    sql(
        "UPDATE usage_record SET seconds=seconds+?,byte_seconds=byte_seconds+? WHERE instance=?",
        elapsed,
        elapsed * memory,
        i["id"],
    )
    sql(
        "UPDATE instance SET last=?,memory=?,ended=? WHERE id=?",
        now,
        memory,
        now if ended else None,
        i["id"],
    )


def meter():
    while True:
        with lock:
            for row in sql("SELECT * FROM instance WHERE ended IS NULL").fetchall():
                try:
                    record(row)
                except Exception:
                    portal.logger.exception("Meter unavailable")
        time.sleep(5)


@portal.post("/api/apps")
@auth
def deploy():
    name = request.form.get("name", "").strip()
    mode = request.form.get("mode", "web")
    if not re.fullmatch("[A-Za-z0-9_-]{1,40}", name) or mode not in [
        "web",
        "shell",
        "data",
    ]:
        abort(400, "Check name and mode.")
    file = request.files.get("file")
    if mode != "shell" and not file:
        abort(400, "Select a ZIP.")
    token = secrets.token_hex(12)
    try:
        id = sql(
            "INSERT INTO app(tenant,name,mode,token) VALUES(?,?,?,?)",
            g.uid,
            name,
            mode,
            token,
        ).lastrowid
    except sqlite3.IntegrityError:
        abort(409, "Choose a different app name.")
    image = "ubuntu:24.04" if mode == "shell" else "mc-" + token + ":v1"
    sql(
        "INSERT INTO deployment(app,image,status,logs) VALUES(?,?,'building','')",
        id,
        image,
    )
    a = owned(id)
    logs = ""
    try:
        # Allow existing applications to serve traffic during the build.
        lock.release()
        try:
            logs = driver.build(a, file.stream if file else None)
        finally:
            lock.acquire()
        resize(a, 1)
        sql("UPDATE deployment SET status='ready',logs=? WHERE app=?", logs, id)
    except Exception as exc:
        logs = (logs + "\n" + str(exc))[-16000:]
        sql("UPDATE deployment SET status='failed',logs=? WHERE app=?", logs, id)
        return (
            dict(error="Deployment failed. Open Logs for details.", logs=logs, id=id),
            422,
        )
    return describe(owned(id)), 201


@portal.get("/api/apps/<int:id>/logs")
@auth
def logs(id):
    a = owned(id)
    if request.args.get("follow") == "1":
        key = g.key

        def snapshots():
            while True:
                with lock:
                    if not one(
                        "SELECT 1 FROM api_key WHERE hash=? AND tenant=? AND expires>?",
                        key,
                        a["tenant"],
                        time.time(),
                    ) or not one("SELECT 1 FROM app WHERE id=? AND deleted=0", id):
                        return
                    line = json.dumps(read_logs(a, id)) + "\n"
                yield line
                time.sleep(2)

        return Response(snapshots(), mimetype="application/x-ndjson")
    return read_logs(a, id)


def read_logs(a, id):
    output = one("SELECT logs FROM deployment WHERE app=?", id)[0]
    for i in live(a):
        output += "\n\nInstance " + i["cid"][:12] + "\n" + driver.logs(i["cid"])
    return dict(logs=output)


@portal.route("/api/apps/<int:id>", methods=["GET", "DELETE"])
@auth
def detail(id):
    a = owned(id)
    if request.method == "GET":
        return describe(a)
    if a["status"] == "building":
        abort(409)
    resize(a, 0)
    driver.cleanup(a)
    sql("UPDATE app SET deleted=1,env='{}' WHERE id=?", id)
    sql("UPDATE deployment SET logs='' WHERE app=?", id)
    return {"ok": True}


@portal.post("/api/apps/<int:id>/<any(start,stop,restart,scale,env):action>")
@auth
def change(id, action):
    a = owned(id)
    if a["status"] != "ready":
        abort(409, "Only successful deployments can run.")
    if action == "scale":
        n = request.get_json().get("count")
        if a["mode"] != "web" or type(n) != int or not 1 <= n <= 3:
            abort(400, "Web apps support 1–3 replicas.")
        sql("UPDATE app SET desired=? WHERE id=?", n, id)
    if action == "env":
        env = request.get_json()
        if (
            a["mode"] == "shell"
            or not isinstance(env, dict)
            or len(env) > 20
            or any(
                not re.fullmatch("APP_[A-Z0-9_]{1,50}", k)
                or not isinstance(v, str)
                or len(v) > 512
                or "\x00" in v
                for k, v in env.items()
            )
        ):
            abort(400, "Use APP_ names and short string values.")
        sql("UPDATE app SET env=? WHERE id=?", json.dumps(env), id)
        if not live(a):
            return describe(owned(id))
    if action in ("restart", "stop", "env"):
        resize(a, 0)
    a = owned(id)
    if action != "stop":
        resize(a, a["desired"])
    return describe(a)


@proxy.route(
    "/<token>/",
    defaults={"path": ""},
    methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
)
@proxy.route("/<token>/<path:path>", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def forward(token, path):
    with lock:
        a = one(JOIN + "WHERE token=? AND deleted=0 AND mode!='shell'", token)
        if not a:
            abort(404)
        instances = live(a)
        if not instances:
            abort(503)
        idx = turn.get(token, 0) % len(instances)
        turn[token] = idx + 1
        i = instances[idx]
    headers = {"Content-Type": request.content_type or "application/octet-stream"}
    with requests.Session() as client:
        client.trust_env = False
        try:
            r = client.request(
                request.method,
                f"http://127.0.0.1:{i['port']}/" + requests.utils.quote(path, safe="/"),
                params=list(request.args.items(multi=True)),
                data=request.get_data(),
                headers=headers,
                timeout=8,
                allow_redirects=False,
            )
        except requests.RequestException:
            abort(502)
    out = Response(
        r.content,
        status=r.status_code,
        content_type=r.headers.get("Content-Type", "text/plain"),
    )
    out.headers["X-Instance"] = i["cid"][:12]
    out.headers["Cache-Control"] = "no-store"
    if "Location" in r.headers:
        location = r.headers["Location"]
        if location.startswith("/"):
            out.headers["Location"] = "/" + token + location
        elif location.startswith("."):
            out.headers["Location"] = location
    return out


def run(engine, path):
    setup(engine, path)
    router = make_server("127.0.0.1", 9000, proxy, threaded=True)
    threading.Thread(target=router.serve_forever, daemon=True).start()
    threading.Thread(target=meter, daemon=True).start()
    portal.run(host="127.0.0.1", port=5050, threaded=True, use_reloader=False)


if __name__ == "__main__":
    os.umask(0o077)
    (root / "instance").mkdir(exist_ok=True)
    run(Engine(), root / "instance/cloud.db")
