import json, os, signal, subprocess
from config import DATA_DIR

manifest = DATA_DIR / 'processes.json'
if not manifest.exists():
    print('No process manifest found.')
    raise SystemExit(0)
for item in json.loads(manifest.read_text(encoding='utf-8')):
    pid = int(item['pid'])
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.kill(pid, signal.SIGTERM)
        print(f"Stopped {item['name']} (PID {pid})")
    except ProcessLookupError:
        print(f"Already stopped: {item['name']} (PID {pid})")
    except Exception as exc:
        print(f"Could not stop {item['name']}: {exc}")
manifest.unlink(missing_ok=True)
