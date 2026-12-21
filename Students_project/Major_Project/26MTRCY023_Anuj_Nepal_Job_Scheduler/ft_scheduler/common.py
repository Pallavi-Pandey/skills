import json
import socket

# Job States
PENDING = "PENDING"
RUNNING = "RUNNING"
CHECKPOINTED = "CHECKPOINTED"
DONE = "DONE"
FAILED = "FAILED"

# Network & Fault-Tolerance Parameters
HEARTBEAT_INTERVAL = 2.0      # seconds
MISSED_HB_THRESHOLD = 3       # dead after 3 missed heartbeats (6s)
WORKER_TIMEOUT = HEARTBEAT_INTERVAL * MISSED_HB_THRESHOLD
PRIMARY_TIMEOUT = 5.0         # backup promotes itself if primary silent > 5s
CHECKPOINT_STEP = 25000       # checkpoint every N numbers checked

def send_msg(sock, msg: dict):
    data = (json.dumps(msg) + "\n").encode("utf-8")
    sock.sendall(data)

def recv_msg(sock_file):
    line = sock_file.readline()
    if not line:
        return None
    return json.loads(line.decode("utf-8"))

def rpc(host: str, port: int, msg: dict, timeout: float = 3.0):
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            send_msg(sock, msg)
            f = sock.makefile("rb")
            return recv_msg(f)
    except Exception:
        return None

def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True