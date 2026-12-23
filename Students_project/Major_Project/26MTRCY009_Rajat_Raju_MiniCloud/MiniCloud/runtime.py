"""Only this module needs Docker. Use trusted classroom samples only."""

import shutil, stat, tempfile, time, zipfile, socket
from pathlib import Path
import docker
from docker.errors import NotFound

# app.py uses umask 077. Docker COPY can preserve 0600 files and 0700
# directories. Make only the image's app tree readable before dropping root.
DOCKERFILE = """FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir gunicorn -r requirements.txt
COPY . .
RUN chmod -R a+rX,go-w /srv
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
RUN test -r /srv/app.py && test -x /srv && test -w /data
EXPOSE 5000
CMD ["gunicorn","--bind","0.0.0.0:5000","--access-logfile","-","app:app"]
"""


def unpack(stream, root):
    with zipfile.ZipFile(stream) as archive:
        items = archive.infolist()
        if len(items) > 250 or sum(i.file_size for i in items) > 20 * 1024**2:
            raise ValueError("Limit is 250 entries and 20 MiB extracted.")
        for item in items:
            path = Path(item.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in item.filename
                or stat.S_ISLNK(item.external_attr >> 16)
            ):
                raise ValueError("Unsafe ZIP path or link.")
            if "__MACOSX" in path.parts or path.name == ".DS_Store":
                continue
            if (
                path.name.lower() in ("dockerfile", ".dockerignore", ".env")
                or ".git" in path.parts
            ):
                raise ValueError("Remove Docker files, .env and .git.")
            if item.is_dir():
                continue
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as src, target.open("xb") as dest:
                shutil.copyfileobj(src, dest)
        for required in ("app.py", "requirements.txt"):
            if not (root / required).is_file():
                raise ValueError("Missing " + required + " at ZIP root.")
        (root / "Dockerfile").write_text(DOCKERFILE)


class Engine:
    def __init__(self):
        self.client = docker.from_env(timeout=180)
        self.client.ping()

    def build(self, a, stream):
        if a["mode"] == "shell":
            self.client.images.pull(a["image"])
            return "Ubuntu ready"
        with tempfile.TemporaryDirectory() as folder:
            unpack(stream, Path(folder))
            logs = ""
            for event in self.client.api.build(
                path=folder, tag=a["image"], rm=True, forcerm=True, decode=True
            ):
                logs = (logs + event.get("stream", "") + event.get("error", ""))[
                    -16000:
                ]
                if "error" in event:
                    raise ValueError(logs)
            self.client.images.get(a["image"])
            return logs

    def launch(self, a, env):
        network = "mc-" + a["token"]
        try:
            self.client.networks.get(network)
        except NotFound:
            self.client.networks.create(network, driver="bridge")
        shell = a["mode"] == "shell"
        opts = {}
        if shell:
            opts.update(command=["sleep", "infinity"], user="10001:10001")
        else:
            opts["ports"] = {"5000/tcp": ("127.0.0.1", None)}
        if a["mode"] == "data":
            opts["volumes"] = {network + "-data": {"bind": "/data", "mode": "rw"}}
        c = self.client.containers.run(
            a["image"],
            detach=True,
            network=network,
            environment=env,
            labels={"minicloud": a["token"]},
            mem_limit="256m",
            nano_cpus=500000000,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            pids_limit=96,
            **opts
        )
        try:
            for _ in range(50):
                c.reload()
                if c.status == "exited":
                    break
                if c.status == "running":
                    if shell:
                        return c.id, None
                    ports = c.ports.get("5000/tcp")
                    if ports:
                        port = int(ports[0]["HostPort"])
                        try:
                            with socket.create_connection(
                                ("127.0.0.1", port), timeout=0.3
                            ) as sock:
                                sock.settimeout(1)
                                sock.sendall(
                                    b"GET / HTTP/1.0\r\nHost: localhost\r\n\r\n"
                                )
                                if sock.recv(16).startswith(b"HTTP/"):
                                    return c.id, port
                        except OSError:
                            pass
                time.sleep(0.2)
            raise ValueError("Startup failed. " + self.logs(c.id))
        except Exception:
            c.remove(force=True)
            raise

    def logs(self, cid):
        return (
            self.client.containers.get(cid)
            .logs(tail=80)
            .decode(errors="replace")[-12000:]
        )

    def sample(self, cid):
        try:
            c = self.client.containers.get(cid)
            if c.status != "running":
                return None
            return c.stats(stream=False, one_shot=True)["memory_stats"].get("usage", 0)
        except NotFound:
            return None

    def remove(self, cid):
        try:
            c = self.client.containers.get(cid)
            c.stop(timeout=3)
            c.remove()
        except NotFound:
            pass

    def cleanup(self, a):
        name = "mc-" + a["token"]
        for collection, key in [
            (self.client.networks, name),
            (self.client.volumes, name + "-data"),
        ]:
            try:
                collection.get(key).remove()
            except NotFound:
                pass
        if a["mode"] != "shell":
            try:
                self.client.images.remove(a["image"])
            except NotFound:
                pass
