from collections import Counter
import os
import sqlite3
import subprocess
import sys
from flask import Flask, jsonify, render_template_string, request
from common import rpc

app = Flask(__name__)
SCHEDULERS = [("127.0.0.1", 5000), ("127.0.0.1", 5001)]

PROCS = {}          # name -> subprocess.Popen
BYZANTINE_MODE = False


def get_cmds():
    byz_flag = ["--byzantine"] if BYZANTINE_MODE else []
    cmds = {
        "primary": [sys.executable, "scheduler.py", "--role", "primary", "--port", "5000", "--peer-port", "5001", "--db", "primary.db"] + byz_flag,
        "backup":  [sys.executable, "scheduler.py", "--role", "backup",  "--port", "5001", "--db", "backup.db"] + byz_flag,
        "W1":      [sys.executable, "worker.py", "--id", "W1", "--max-jobs", "999"],
        "W2":      [sys.executable, "worker.py", "--id", "W2", "--max-jobs", "999"],
    }
    if BYZANTINE_MODE:
        cmds["W3"] = [sys.executable, "worker.py", "--id", "W3", "--max-jobs", "999", "--corrupt"]
    return cmds


def is_alive(name):
    p = PROCS.get(name)
    return p is not None and p.poll() is None


def start_node(name):
    cmds = get_cmds()
    if name not in cmds or is_alive(name):
        return False
    PROCS[name] = subprocess.Popen(cmds[name])
    return True


def kill_node(name):
    p = PROCS.get(name)
    if p is not None and p.poll() is None:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(p.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            p.kill()
        try:
            p.wait(timeout=3)
        except Exception:
            pass
    PROCS.pop(name, None)
    return True


def stop_all_nodes():
    for name in list(PROCS.keys()):
        kill_node(name)


def call_any(msg):
    for h, p in SCHEDULERS:
        r = rpc(h, p, msg, timeout=1.5)
        if r and r.get("ok"):
            return r, f"{h}:{p}"
    return None, None


def compute_majority(jobs):
    by_job = {}
    for j in jobs:
        if j["state"] == "DONE" and j["result"] is not None:
            by_job.setdefault(j["job_id"], []).append(j["result"])
    summary = []
    for jid, results in by_job.items():
        if len(results) >= 3:
            accepted, votes = Counter(results).most_common(1)[0]
            summary.append({
                "job_id": jid,
                "accepted": accepted,
                "votes": votes,
                "total": len(results),
                "all_results": results,
            })
    return summary


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Fault-Tolerant Job Scheduler</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0b1220; color: #e2e8f0; margin: 0; padding: 24px; }
    .container { max-width: 1100px; margin: auto; }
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
    .nodes { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-top: 12px; }
    .node-box { background: #0b1220; border: 1px solid #24324a; border-radius: 8px; padding: 12px; }
    .node-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; font-weight: bold; font-size: 13px; }
    .vote-box { background: #064e3b; border: 1px solid #10b981; color: #a7f3d0; padding: 10px 14px; border-radius: 8px; margin-top: 10px; font-size: 13px; }
    .toggle-wrap { display: flex; align-items: center; gap: 10px; background: #0b1220; border: 1px solid #24324a; padding: 8px 12px; border-radius: 8px; font-size: 13px; cursor: pointer; user-select: none; }
    .toggle-wrap input { width: 16px; height: 16px; accent-color: #a78bfa; cursor: pointer; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Fault-Tolerant Replicated Job Scheduler <small id="modeBadge" style="color:#94a3b8; font-size:15px;"></small></h1>
    <div class="status-bar" id="statusBar">Connecting to scheduler...</div>

    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <h3 style="margin:0;">Cluster Control Panel</h3>
        <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
          <label class="toggle-wrap">
            <input type="checkbox" id="byzToggle" onchange="toggleByzantine(this.checked)" />
            <span>Byzantine Mode (3 workers + voting)</span>
          </label>
          <button onclick="clusterAction('start_all')">Start All Nodes</button>
          <button class="danger" onclick="clusterAction('stop_all')">Stop All</button>
          <button class="secondary" onclick="clusterAction('reset_dbs')">Reset DBs</button>
        </div>
      </div>
      <div class="nodes" id="nodesGrid"></div>
    </div>

    <div class="card">
      <h3 style="margin-top:0;" id="submitTitle">Submit Prime-Counting Job</h3>
      <form id="jobForm" style="display:flex; gap:10px; flex-wrap:wrap;">
        <input id="jobId" placeholder="Job ID (e.g. job1)" required />
        <input id="startNum" type="number" value="1" placeholder="Start" required />
        <input id="endNum" type="number" value="200000" placeholder="End" required />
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
      <div id="majorityBox"></div>
    </div>
  </div>

  <script>
    const LABELS = {
      primary: 'Primary (5000)',
      backup:  'Backup (5001)',
      W1:      'Worker W1',
      W2:      'Worker W2',
      W3:      'Worker W3 (Corrupt)'
    };

    async function nodeAction(name, action) {
      await fetch(`/api/node/${name}/${action}`, { method: 'POST' });
      refresh();
    }

    async function clusterAction(action) {
      await fetch(`/api/cluster/${action}`, { method: 'POST' });
      refresh();
    }

    async function toggleByzantine(enabled) {
      document.getElementById('submitMsg').innerText =
        enabled ? 'Switched to Byzantine Mode (3 replicas + W3 corrupt). Click "Start All Nodes".'
                : 'Switched to Normal Mode (1 replica). Click "Start All Nodes".';
      await fetch('/api/mode/byzantine', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled })
      });
      refresh();
    }

    async function resetJobs() {
      await fetch('/api/jobs/reset', { method: 'POST' });
      document.getElementById('jobId').value = '';
      document.getElementById('startNum').value = '1';
      document.getElementById('endNum').value = '200000';
      document.getElementById('submitMsg').innerText = 'Previous jobs cleared — ready for new Job IDs.';
      refresh();
    }

    async function refresh() {
      const res = await fetch('/api/status');
      const data = await res.json();

      document.getElementById('byzToggle').checked = Boolean(data.byzantine);
      document.getElementById('modeBadge').innerText = data.byzantine ? '(Byzantine 3-Worker Voting)' : '(Normal Mode · 1 Replica)';
      document.getElementById('modeBadge').style.color = data.byzantine ? '#a78bfa' : '#94a3b8';
      document.getElementById('submitTitle').innerText =
        data.byzantine ? 'Submit Prime-Counting Job (Runs on 3 Replicas)' : 'Submit Prime-Counting Job (Single Replica)';

      document.getElementById('nodesGrid').innerHTML = Object.keys(data.nodes).map(name => {
        const up = data.nodes[name];
        return `
          <div class="node-box">
            <div class="node-header">
              <span>${LABELS[name] || name}</span>
              <span class="badge ${up ? 'UP' : 'DOWN'}">${up ? 'UP' : 'DOWN'}</span>
            </div>
            <div style="display:flex; gap:8px;">
              <button onclick="nodeAction('${name}', 'start')" ${up ? 'disabled' : ''}>Start</button>
              <button class="danger" onclick="nodeAction('${name}', 'kill')" ${!up ? 'disabled' : ''}>Kill</button>
            </div>
          </div>`;
      }).join('');

      if (!data.ok) {
        document.getElementById('statusBar').innerHTML = '<b style="color:#fb7185">No scheduler reachable — click "Start All Nodes" below.</b>';
        document.getElementById('jobBody').innerHTML = '<tr><td colspan="7">Start the cluster to view jobs.</td></tr>';
        document.getElementById('majorityBox').innerHTML = '';
        return;
      }

      document.getElementById('statusBar').innerHTML =
        `Active Primary: <b>${data.role.toUpperCase()} (${data.endpoint})</b> &nbsp;|&nbsp; Live Workers: <b>${data.workers.join(', ') || 'None'}</b>`;

      document.getElementById('jobBody').innerHTML = data.jobs.map(j => `
        <tr>
          <td>${j.job_id}</td>
          <td>${j.replica_id}</td>
          <td>${j.range}</td>
          <td>${j.checkpoint}</td>
          <td><span class="badge ${j.state}">${j.state}</span></td>
          <td>${j.worker ?? '-'}</td>
          <td>${j.result ?? '-'}</td>
        </tr>`).join('') || '<tr><td colspan="7">No jobs yet. Submit one above!</td></tr>';

      const maj = data.byzantine ? (data.majority || []).map(m => `
        <div class="vote-box">
          <b>[BYZANTINE MAJORITY] ${m.job_id}</b> — Accepted Result: <b>${m.accepted}</b>
          (${m.votes}/${m.total} votes) &nbsp;|&nbsp; Raw Worker Results: [${m.all_results.join(', ')}]
        </div>`).join('') : '';
      document.getElementById('majorityBox').innerHTML = maj;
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
      document.getElementById('submitMsg').innerText =
        data.ok ? `Submitted ${payload.job_id} (${data.replicas} replica${data.replicas > 1 ? 's' : ''})!` : `Error: ${data.error}`;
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
    cmds = get_cmds()
    nodes = {name: is_alive(name) for name in cmds}
    resp, endpoint = call_any({"type": "status"})
    if not resp:
        return jsonify({"ok": False, "nodes": nodes, "byzantine": BYZANTINE_MODE})
    resp["endpoint"] = endpoint
    resp["nodes"] = nodes
    resp["byzantine"] = BYZANTINE_MODE
    resp["majority"] = compute_majority(resp.get("jobs", []))
    return jsonify(resp)


@app.route("/api/mode/byzantine", methods=["POST"])
def api_mode_byzantine():
    global BYZANTINE_MODE
    body = request.get_json(force=True)
    BYZANTINE_MODE = bool(body.get("enabled", False))
    stop_all_nodes()
    return jsonify({"ok": True, "byzantine": BYZANTINE_MODE})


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
    if name not in get_cmds():
        return jsonify({"ok": False, "error": "Unknown node"}), 404
    if action == "start":
        start_node(name)
    elif action == "kill":
        kill_node(name)
    return jsonify({"ok": True})


@app.route("/api/cluster/<action>", methods=["POST"])
def api_cluster(action):
    if action == "start_all":
        for name in get_cmds():
            start_node(name)
    elif action == "stop_all":
        stop_all_nodes()
    elif action == "reset_dbs":
        stop_all_nodes()
        for db in ("primary.db", "backup.db"):
            if os.path.exists(db):
                os.remove(db)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False)