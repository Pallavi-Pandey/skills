"""
Web dashboard for the Mini Hypervisor Simulator (optional visual layer).

Run:  python dashboard.py     then open http://localhost:8000
No libraries needed (Python standard library only). It reuses hypervisor_sim.py, so every button
runs exactly the same command, with the same rules, as the terminal version.
"""
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import hypervisor_sim as h

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = {"hv": h.Hypervisor()}


def snapshot():
    hv = STATE["hv"]
    return {
        "cores": h.PHYSICAL_CORES, "ratio": h.OVERCOMMIT_RATIO,
        "vcpu_total": h.TOTAL_VCPU_CAPACITY, "vcpu_used": hv.vcpu_used,
        "mem_total": h.TOTAL_MEMORY_MB, "mem_used": hv.memory_used,
        "vms": [{"name": v.name, "state": v.state, "vcpu": v.vcpu, "memory_mb": v.memory_mb,
                 "disk_gb": v.disk_gb, "memory_reserved": v.memory_reserved, "ready_ticks": v.ready_ticks}
                for v in hv.vms.values()],
        "templates": hv.templates,
        "last_tick": hv.last_tick,
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            with open(os.path.join(HERE, "dashboard.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self._send(200, json.dumps(snapshot()))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/cmd":
            out = h.execute(STATE["hv"], str(body.get("cmd", "")))
            self._send(200, json.dumps({"output": out or "", "state": snapshot()}))
        elif self.path == "/api/reset":
            STATE["hv"] = h.Hypervisor()
            self._send(200, json.dumps({"output": "Host reset.", "state": snapshot()}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    url = f"http://localhost:{port}"
    print(f"Mini Hypervisor dashboard running at {url}  (Ctrl+C to stop)")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
