#!/usr/bin/env python3
"""Multi-client TCP chat server using one thread per connected client."""
import argparse
import socket
import threading

# Shared state: nickname -> ClientConnection
clients = {}
clients_lock = threading.Lock()


class ClientConnection:
    def __init__(self, sock, address):
        self.sock = sock
        self.address = address
        self.nickname = None
        self.send_lock = threading.Lock()

    def send(self, message):
        """Send one complete newline-terminated protocol frame."""
        data = (message + "\n").encode("utf-8")
        with self.send_lock:
            self.sock.sendall(data)


def broadcast(message, exclude=None):
    """Send a message to all clients except the optional excluded client."""
    with clients_lock:
        recipients = list(clients.values())
    for recipient in recipients:
        if recipient is exclude:
            continue
        try:
            recipient.send(message)
        except OSError:
            # The recipient thread will clean up its own dead connection.
            pass


def remove_client(client):
    """Remove a client safely and notify everyone after releasing the lock."""
    nickname = client.nickname
    if nickname is None:
        return
    with clients_lock:
        if clients.get(nickname) is client:
            del clients[nickname]
            removed = True
        else:
            removed = False
    if removed:
        broadcast(f"INFO|{nickname} left the chat")
        print(f"[-] {nickname} disconnected", flush=True)


def handle_client(sock, address):
    client = ClientConnection(sock, address)
    buffer = ""
    print(f"[+] Connection from {address}", flush=True)
    try:
        # Read the first complete frame. TCP recv() boundaries are arbitrary.
        while "\n" not in buffer:
            chunk = sock.recv(4096)
            if not chunk:
                return
            buffer += chunk.decode("utf-8", errors="replace")
            if len(buffer) > 8192:
                client.send("ERR|Input line too long")
                return

        first_line, buffer = buffer.split("\n", 1)
        fields = first_line.rstrip("\r").split("|", 1)
        if len(fields) != 2 or fields[0] != "JOIN":
            client.send("ERR|First command must be JOIN|nickname")
            return

        nickname = fields[1].strip()
        if not nickname or "|" in nickname or len(nickname) > 20:
            client.send("ERR|Nickname must be 1-20 characters and cannot contain |")
            return

        with clients_lock:
            if nickname in clients:
                accepted = False
            else:
                client.nickname = nickname
                clients[nickname] = client
                accepted = True

        if not accepted:
            client.send("ERR|Nickname already in use")
            return

        client.send(f"OK|Welcome, {nickname}")
        broadcast(f"INFO|{nickname} joined the chat", exclude=client)
        print(f"[+] {nickname} joined", flush=True)

        while True:
            # Process every complete line already buffered.
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.rstrip("\r")
                if not line:
                    continue
                if line == "USERS":
                    with clients_lock:
                        names = ", ".join(sorted(clients))
                    client.send(f"USERS|{names}")
                elif line == "QUIT":
                    client.send("OK|Goodbye")
                    return
                elif line.startswith("ALL|"):
                    message = line[4:]
                    if message:
                        broadcast(f"MSG|{client.nickname}|{message}")
                elif line.startswith("PRIVATE|"):
                    parts = line.split("|", 2)
                    if len(parts) != 3 or not parts[1].strip() or not parts[2]:
                        client.send("ERR|Usage: /msg <user> <text>")
                        continue
                    target_name, message = parts[1].strip(), parts[2]
                    with clients_lock:
                        target = clients.get(target_name)
                    if target is None:
                        client.send(f"ERR|User '{target_name}' is not online")
                    else:
                        try:
                            target.send(f"PRIVATE|{client.nickname}|{message}")
                            client.send(f"OK|Private message sent to {target_name}")
                        except OSError:
                            client.send(f"ERR|Could not deliver message to {target_name}")
                else:
                    client.send("ERR|Unknown command")

            chunk = sock.recv(4096)
            if not chunk:  # empty recv means the peer has disconnected
                break
            buffer += chunk.decode("utf-8", errors="replace")
            if len(buffer) > 65536:
                client.send("ERR|Input buffer too large")
                break

    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    finally:
        remove_client(client)
        try:
            sock.close()
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser(description="Simple multi-client TCP chat server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address")
    parser.add_argument("--port", type=int, default=5000, help="TCP port")
    args = parser.parse_args()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((args.host, args.port))
    server.listen(20)
    print(f"Chat server listening on {args.host}:{args.port}", flush=True)
    print("Waiting for clients. Press Ctrl+C to stop.", flush=True)
    try:
        while True:
            client_sock, address = server.accept()
            thread = threading.Thread(
                target=handle_client,
                args=(client_sock, address),
                daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\nServer stopping...", flush=True)
    finally:
        server.close()


if __name__ == "__main__":
    main()
