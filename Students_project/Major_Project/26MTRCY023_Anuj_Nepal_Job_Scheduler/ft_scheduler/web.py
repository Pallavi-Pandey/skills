import os
import sqlite3
import subprocess
import sys
from flask import Flask, jsonify, render_template_string, request
from common import rpc

app = Flask(__name__)
SCHEDULERS = [("127.0.0.1", 5000), ("127.0.0.1", 5001)]

# Tracks subprocesses started from the web UI
PROCS = {}  # name -> subprocess.Popen

CMDS = {
    "primary": [sys.executable, "scheduler.py", "--role", "primary", "--port", "5000", "--peer-port", "5001", "--db", "primary.db"],
    "backup":  [sys.executable, "scheduler.py", "--role", "backup",  "--port", "5001", "--db", "backup.db"],
    "W1":      [sys.executable, "worker.py", "--id", "W1", "--max-jobs", "3"],
    "W2":      [sys.executable, "worker.py", "--id", "W2", "--max-jobs", "3"],
}


def is_alive(name):
    p = PROCS.get(name)
    return p is not None and p.poll() is None


def start_node(name):
    if is_alive(name):
        return False
    PROCS[name] = subprocess.Popen(CMDS[name])
    return True


def kill_node(name):
    p = PROCS.get(name)
    if p is not None and p.poll() is None:
        p.kill()
        p.wait(timeout=3)
        return True
    return False


def call_any(msg):
    for h, p in SCHEDULERS:
        r = rpc(h, p, msg, timeout=1.5)
        if r and r.get("ok"):
            return r, f"{h}:{p}"
    return None, None


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Fault-Tolerant Job Scheduler</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0b1220; color: #e2e8f0; margin: 0; padding: 24px; }
    .container { max-width: 1050px; margin: auto; }
    h1 { color: #55e6c1; margin-bottom: 4px; }
    .card { background: #131f35; border: 1px solid #24324a; border-radius: 10px; padding: 16px; margin-top: 16px; }
    input, button { padding: 8px 12px; border-radius: 6px; border: 1px solid #24324a; background: #0b1220; color: #fff; font-size: 13px; }
    button { background: #55e6c1; color: #08101d; font-weight: bold; cursor: pointer; border: none; }
    button:hover { opacity: 0.9; }
    button.danger { background: #e11d48; color: #fff; }
    button.secondary { background: #334155; color: #e2e8f0; }
    button:disabled { opacity: 0.4; cursor: not-allowed; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 14px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid #24324a; }
    .badge { padding: 3px 8px; border-radius: 99px; font-size: 12px; font-weight: bold; }
    .DONE { background: #065f46; color: #a7f3d0; }
    .RUNNING { background: #1e40af; color: #bfdbfe; }
    .CHECKPOINTED { background: #92400e; color: #fde68a; }
    .PENDING { background: #334155; color: #e2e8f0; }
    .FAILED { background: #9f1239; color: #fecdd3; }
    .UP { background: #065f46; color: #a7f3d0; }
    .DOWN { background: #9f1239; color: #fecdd3; }
    .status-bar { display: flex; gap: 20px; font-size: 14px; color: #94a3b8; margin-top: 6px; }
    .status-bar b { color: #55e6c1; }
    .nodes { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-top: 10px; }
    .node-box { background: #0b1220; border: 1px solid #24324a; border-radius: 8px; padding: 12px; }
    .node-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; font-weight: bold; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Fault-Tolerant Replicated Job Scheduler</h1>
    <div class="status-bar" id="statusBar">Connecting to scheduler...</div>

    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <h3 style="margin:0;">Cluster Control Panel</h3>
        <div style="display:flex; gap:8px;">
          <button onclick="clusterAction('start_all')">Start All Nodes</button>
          <button class="danger" onclick="clusterAction('stop_all')">Stop All</button>
          <button class="secondary" onclick="clusterAction('reset_dbs')">Reset DBs</button>
        </div>
      </div>
      <div class="nodes" id="nodesGrid"></div>
    </div>

    <div class="card">
      <h3 style="margin-top:0;">Submit Prime-Counting Job</h3>
      <form id="jobForm" style="display:flex; gap:10px; flex-wrap:wrap;">
        <input id="jobId" placeholder="Job ID (e.g. job1)" required />
        <input id="startNum" type="number" value="1" placeholder="Start" required />
        <input id="endNum" type="number" value="500000" placeholder="End" required />
        <button type="submit">Submit Job</button>
        <button type="button" class="secondary" onclick="resetJobs()">Reset Jobs</button>
      </form>
      <div id="submitMsg" style="margin-top:8px; font-size:13px; color:#55e6c1;"></div>
    </div>

    <div class="card">
      <h3 style="margin-top:0;">Live Job Table <small style="color:#64748b;">(auto-refreshes every 1.5s)</small></h3>
      <table>
        <thead>
          <tr><th>JOB_ID</th><th>REP</th><th>RANGE</th><th>CHECKPOINT</th><th>STATE</th><th>WORKER</th><th>RESULT</th></tr>
        </thead>
        <tbody id="jobBody"></tbody>
      </table>
    </div>
  </div>

  <script>
    const LABELS = {
      primary: 'Primary Scheduler (5000)',
      backup:  'Backup Scheduler (5001)',
      W1:      'Worker W1',
      W2:      'Worker W2'
    };

    async function nodeAction(name, action) {
      await fetch(`/api/node/${name}/${action}`, { method: 'POST' });
      refresh();
    }

    async function clusterAction(action) {
      await fetch(`/api/cluster/${action}`, { method: 'POST' });
      refresh();
    }

    async function resetJobs() {
      await fetch('/api/jobs/reset', { method: 'POST' });
      document.getElementById('jobId').value = '';
      document.getElementById('startNum').value = '1';
      document.getElementById('endNum').value = '500000';
      document.getElementById('submitMsg').innerText = 'Previous jobs cleared — ready for new Job IDs.';
      refresh();
    }

    async function refresh() {
      const res = await fetch('/api/status');
      const data = await res.json();

      const nodesHtml = Object.keys(LABELS).map(name => {
        const up = data.nodes[name];
        return `
          <div class="node-box">
            <div class="node-header">
              <span>${LABELS[name]}</span>
              <span class="badge ${up ? 'UP' : 'DOWN'}">${up ? 'RUNNING' : 'STOPPED'}</span>
            </div>
            <div style="display:flex; gap:8px;">
              <button onclick="nodeAction('${name}', 'start')" ${up ? 'disabled' : ''}>Start</button>
              <button class="danger" onclick="nodeAction('${name}', 'kill')" ${!up ? 'disabled' : ''}>Kill</button>
            </div>
          </div>`;
      }).join('');
      document.getElementById('nodesGrid').innerHTML = nodesHtml;

      if (!data.ok) {
        document.getElementById('statusBar').innerHTML = '<b style="color:#fb7185">No scheduler reachable — click "Start All Nodes" below.</b>';
        document.getElementById('jobBody').innerHTML = '<tr><td colspan="7">Start the cluster to view jobs.</td></tr>';
        return;
      }

      document.getElementById('statusBar').innerHTML =
        `Active Primary: <b>${data.role.toUpperCase()} (${data.endpoint})</b> &nbsp;|&nbsp; Live Workers: <b>${data.workers.join(', ') || 'None'}</b>`;

      const rows = data.jobs.map(j => `
        <tr>
          <td>${j.job_id}</td>
          <td>${j.replica_id}</td>
          <td>${j.range}</td>
          <td>${j.checkpoint}</td>
          <td><span class="badge ${j.state}">${j.state}</span></td>
          <td>${j.worker ?? '-'}</td>
          <td>${j.result ?? '-'}</td>
        </tr>`).join('');
      document.getElementById('jobBody').innerHTML = rows || '<tr><td colspan="7">No jobs yet. Submit one above!</td></tr>';
    }

    document.getElementById('jobForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = {
        job_id: document.getElementById('jobId').value,
        start_num: Number(document.getElementById('startNum').value),
        end_num: Number(document.getElementById('endNum').value)
      };
      const res = await fetch('/api/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      document.getElementById('submitMsg').innerText = data.ok ? `Submitted ${payload.job_id}!` : `Error: ${data.error}`;
      refresh();
    });

    refresh();
    setInterval(refresh, 1500);
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/status")
def api_status():
    nodes = {name: is_alive(name) for name in CMDS}
    resp, endpoint = call_any({"type": "status"})
    if not resp:
        return jsonify({"ok": False, "nodes": nodes})
    resp["endpoint"] = endpoint
    resp["nodes"] = nodes
    return jsonify(resp)


@app.route("/api/submit", methods=["POST"])
def api_submit():
    body = request.get_json(force=True)
    resp, _ = call_any({
        "type": "submit",
        "job_id": body["job_id"],
        "start_num": int(body["start_num"]),
        "end_num": int(body["end_num"]),
    })
    return jsonify(resp or {"ok": False, "error": "No scheduler reachable"})


@app.route("/api/jobs/reset", methods=["POST"])
def api_jobs_reset():
    for db in ("primary.db", "backup.db"):
        if os.path.exists(db):
            conn = sqlite3.connect(db)
            conn.execute("DELETE FROM jobs")
            conn.execute("DELETE FROM completions")
            conn.commit()
            conn.close()
    return jsonify({"ok": True})


@app.route("/api/node/<name>/<action>", methods=["POST"])
def api_node(name, action):
    if name not in CMDS:
        return jsonify({"ok": False, "error": "Unknown node"}), 404
    if action == "start":
        start_node(name)
    elif action == "kill":
        kill_node(name)
    return jsonify({"ok": True})


@app.route("/api/cluster/<action>", methods=["POST"])
def api_cluster(action):
    if action == "start_all":
        for name in ("primary", "backup", "W1", "W2"):
            start_node(name)
    elif action == "stop_all":
        for name in list(CMDS.keys()):
            kill_node(name)
    elif action == "reset_dbs":
        for name in list(CMDS.keys()):
            kill_node(name)
        for db in ("primary.db", "backup.db"):
            if os.path.exists(db):
                os.remove(db)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False)