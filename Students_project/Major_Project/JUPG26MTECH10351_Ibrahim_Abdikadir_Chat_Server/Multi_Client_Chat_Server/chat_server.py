"""Multi-client chat server over TCP. One thread per client.

Usage: python3 chat_server.py [--host 127.0.0.1] [--port 5000]
The message format is described in PROTOCOL.md.
"""
import argparse
import os
import re
import socket
import threading

MAX_LINE = 4096          # longest message allowed, in bytes, without the newline
SOCKET_TIMEOUT = 10      # seconds a send may block before the client is dropped
NICK_RULE = re.compile(r"[A-Za-z0-9_-]{1,20}")


class Client:
    """One connected user."""

    def __init__(self, sock, addr):
        self.sock = sock
        self.addr = addr
        self.nick = None
        # Several threads can send to the same client, so sends take turns.
        self.send_lock = threading.Lock()


clients = {}                      # lower-case nickname -> Client
clients_lock = threading.Lock()   # protects every access to clients


# ---------- sending ----------

def encode(cmd, arg="", payload=""):
    return f"{cmd}|{arg}|{payload}\n".encode("utf-8")


def close_connection(client):
    """Wake the client's own thread, which then does the clean-up."""
    try:
        client.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def send(client, cmd, arg="", payload=""):
    try:
        with client.send_lock:
            client.sock.sendall(encode(cmd, arg, payload))
    except OSError:
        close_connection(client)


def broadcast(cmd, arg="", payload="", skip=None):
    # Copy the list under the lock but send outside it, so one slow
    # client cannot block access to the shared dictionary.
    with clients_lock:
        targets = list(clients.values())
    for client in targets:
        if client is not skip:
            send(client, cmd, arg, payload)


# ---------- receiving ----------

def read_lines(sock):
    """Yield complete lines. TCP is a byte stream, so one recv() may hold
    part of a message or several messages. Bytes are buffered until \\n."""
    buffer = b""
    while True:
        try:
            data = sock.recv(1024)
        except socket.timeout:
            continue                     # client is only idle
        if not data:
            return                       # empty recv(): the other side closed
        buffer += data
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            if len(line) > MAX_LINE:
                raise ValueError("message too long")
            yield line.decode("utf-8", errors="replace").rstrip("\r")
        if len(buffer) > MAX_LINE:
            raise ValueError("message too long")


def parse(line):
    """Split CMD|ARG|PAYLOAD. The payload itself may contain '|'."""
    parts = line.split("|", 2) + ["", ""]
    cmd, arg, payload = parts[:3]
    # Remove control characters so nobody can disturb other terminals.
    payload = "".join(ch for ch in payload if ch.isprintable())
    return cmd.strip().upper(), arg.strip(), payload.strip()


# ---------- commands ----------

def register(client, nick):
    if client.nick:
        send(client, "ERR", "ALREADY_REGISTERED", f"You are already {client.nick}")
        return
    if not NICK_RULE.fullmatch(nick):
        send(client, "ERR", "BAD_NICK", "Use 1-20 letters, digits, _ or -")
        return

    # Holding send_lock makes sure OK is the first thing this client gets
    # after it becomes visible to the other threads.
    registered = False
    try:
        with client.send_lock:
            with clients_lock:           # check and insert as one step
                if nick.lower() not in clients:
                    clients[nick.lower()] = client
                    client.nick = nick
                    registered = True
            if registered:
                client.sock.sendall(encode("OK", nick, "Welcome to the chat"))
    except OSError:
        close_connection(client)
        return

    if registered:
        print(f"[+] {nick} joined from {client.addr[0]}:{client.addr[1]}")
        broadcast("JOIN", nick, skip=client)
    else:
        send(client, "ERR", "NICK_TAKEN", f"{nick} is already in use")


def private_message(client, target_name, text):
    with clients_lock:
        target = clients.get(target_name.lower())
    if target is None:
        send(client, "ERR", "NO_SUCH_USER", f"{target_name} is not online")
    elif not text:
        send(client, "ERR", "EMPTY", "Message is empty")
    else:
        send(target, "PRIV", client.nick, text)
        send(client, "SENT", target.nick, text)


def list_users(client):
    with clients_lock:
        names = sorted((c.nick for c in clients.values()), key=str.lower)
    send(client, "USERS", str(len(names)), ",".join(names))


def handle_line(client, line):
    """Process one message. Returns False when the client wants to leave."""
    cmd, arg, payload = parse(line)
    if cmd == "QUIT":
        return False
    if cmd == "NICK":
        register(client, arg)
    elif client.nick is None:
        send(client, "ERR", "NOT_REGISTERED", "Send NICK first")
    elif cmd == "MSG":
        if payload:
            broadcast("MSG", client.nick, payload)
        else:
            send(client, "ERR", "EMPTY", "Message is empty")
    elif cmd == "PRIV":
        private_message(client, arg, payload)
    elif cmd == "USERS":
        list_users(client)
    else:
        send(client, "ERR", "UNKNOWN_CMD", "Unknown command")
    return True


# ---------- client thread ----------

def remove(client, reason):
    with clients_lock:
        if client.nick:
            clients.pop(client.nick.lower(), None)
    client.sock.close()
    if client.nick:
        print(f"[-] {client.nick} left ({reason})")
        broadcast("LEAVE", client.nick, reason)


def handle_client(client):
    reason = "connection lost"
    try:
        for line in read_lines(client.sock):
            if not handle_line(client, line):
                reason = "quit"
                break
    except ValueError:
        reason = "message too long"
        send(client, "ERR", "TOO_LONG", f"Limit is {MAX_LINE} bytes")
    except OSError:                      # includes ConnectionResetError
        pass
    finally:
        remove(client, reason)


def main():
    parser = argparse.ArgumentParser(description="TCP chat server")
    parser.add_argument("--host", default="127.0.0.1",
                        help="address to listen on (0.0.0.0 = all networks)")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name != "nt":                  # allow a quick restart on Linux/macOS
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((args.host, args.port))
    server.listen(50)
    server.settimeout(1)                 # lets Ctrl+C work on Windows too
    print(f"Chat server listening on {args.host}:{args.port} (Ctrl+C to stop)")

    try:
        while True:
            try:
                sock, addr = server.accept()
            except socket.timeout:
                continue
            sock.settimeout(SOCKET_TIMEOUT)
            threading.Thread(target=handle_client, args=(Client(sock, addr),),
                             daemon=True).start()
    except KeyboardInterrupt:
        print("\nServer stopped")
    finally:
        server.close()


if __name__ == "__main__":
    main()
