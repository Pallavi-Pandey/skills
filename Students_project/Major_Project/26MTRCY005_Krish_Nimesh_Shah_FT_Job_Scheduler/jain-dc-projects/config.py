from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
DB_PATH = DATA_DIR / "ftrjs.sqlite3"
API_HOST = "127.0.0.1"
API_PORT = 8000
SCHEDULERS = {
    "scheduler-a": ("127.0.0.1", 8101),
    "scheduler-b": ("127.0.0.1", 8102),
}
WORKER_COUNT = 3
HEARTBEAT_SECONDS = 1.0
LEADER_LEASE_SECONDS = 5.0
JOB_LEASE_SECONDS = 6.0
CHECKPOINT_EVERY = 20_000
POLL_SECONDS = 0.4
