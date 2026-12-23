
import socket
import threading
import argparse

# Shared dictionary: nickname -> socket
clients = {}
clients_lock = threading.Lock()

MAX_LINE = 8192
MAX_NICKNAME = 20
MAX_CLIENTS = 50
send_locks = {}  # socket -> lock; prevents concurrent frame interleaving


def send_message(sock, command, argument="", payload=""):
    """Send one newline-terminated UTF-8 protocol message."""
    message = f"{command}|{argument}|{payload}\n"
    sock.sendall(message.encode("utf-8"))


def broadcast(command, argument="", payload="", exclude=None):
    """Send a message to all registered clients except exclude."""
    with clients_lock:
        recipients = [
            (name, sock)
            for name, sock in clients.items()
            if name != exclude
        ]

    # Do not hold the shared lock while sending network data.
    for name, sock in recipients:
        try:
            send_message(sock, command, argument, payload)
        except OSError:
            # The corresponding client handler will clean up.
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def remove_client(nickname, sock):
    """Remove only the registration owned by this socket."""
    if nickname is None:
        send_locks.pop(sock, None)
        return

    removed = False

    with clients_lock:
        if clients.get(nickname) is sock:
            del clients[nickname]
            removed = True

    send_locks.pop(sock, None)
    if removed:
        print(f"[-] {nickname} disconnected")
        broadcast("INFO", "", f"{nickname} left the chat.")


def register_client(sock, nickname):
    """Validate and atomically register a nickname."""
    if not nickname or len(nickname) > MAX_NICKNAME:
        return "Nickname must contain 1-20 characters."

    if not all(c.isalnum() or c == "_" for c in nickname):
        return "Use only letters, numbers, and underscores."

    with clients_lock:
        if len(clients) >= MAX_CLIENTS:
            return f"Server is full (maximum {MAX_CLIENTS} clients)."

        if any(existing.casefold() == nickname.casefold() for existing in clients):
            return "Nickname already taken (case-insensitive)."

        clients[nickname] = sock
        send_locks.setdefault(sock, threading.Lock())

    return None


def handle_command(sock, nickname, command, argument, payload):
    """Process a command. Return False when the client should exit."""

    if command == "BROADCAST":
        if not payload.strip():
            send_message(sock, "ERROR", "", "Message cannot be empty.")
            return True

        print(f"[PUBLIC] {nickname}: {payload}")
        broadcast("MESSAGE", nickname, payload)
        return True

    elif command == "PRIVATE":
        target = argument

        if not target or not payload.strip():
            send_message(
                sock, "ERROR", "",
                "Usage: /msg <nickname> <message>"
            )
            return True

        with clients_lock:
            target_sock = next(
                (client_sock for name, client_sock in clients.items()
                 if name.casefold() == target.casefold()),
                None
            )

        if target_sock is None:
            send_message(
                sock, "ERROR", "",
                f"User '{target}' is not online."
            )
            return True

        try:
            send_message(target_sock, "PRIVATE", nickname, payload)
            send_message(
                sock, "INFO", "",
                f"[To {target}] {payload}"
            )
        except OSError:
            send_message(
                sock, "ERROR", "",
                f"Could not deliver message to {target}."
            )

        return True

    elif command == "USERS":
        with clients_lock:
            names = sorted(clients.keys())

        send_message(sock, "USERLIST", "", ", ".join(names))
        return True

    elif command == "QUIT":
        send_message(sock, "INFO", "", "Goodbye!")
        return False

    else:
        send_message(
            sock, "ERROR", "",
            f"Unknown command: {command}"
        )
        return True


def handle_client(sock, address):
    """Handle one connected client in a dedicated thread."""
    nickname = None
    buffer = b""

    print(f"[+] Connection from {address}")

    try:
        while True:
            data = sock.recv(4096)

            if not data:
                # TCP connection closed by peer.
                break

            buffer += data

            # Process all complete newline-framed messages.
            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)

                if len(raw_line) > MAX_LINE:
                    send_message(
                        sock, "ERROR", "",
                        "Message too long."
                    )
                    return

                try:
                    line = raw_line.decode("utf-8").rstrip("\r")
                except UnicodeDecodeError:
                    send_message(
                        sock, "ERROR", "",
                        "Invalid UTF-8 message."
                    )
                    return

                parts = line.split("|", 2)

                if len(parts) != 3:
                    send_message(
                        sock, "ERROR", "",
                        "Invalid protocol format."
                    )
                    continue

                command, argument, payload = parts

                # Registration is required before all other commands.
                if nickname is None:
                    if command != "REGISTER":
                        send_message(
                            sock, "ERROR", "",
                            "Register a nickname first."
                        )
                        continue

                    requested_name = argument
                    error = register_client(sock, requested_name)

                    if error:
                        send_message(sock, "ERROR", "", error)
                        continue

                    nickname = requested_name

                    print(f"[+] {nickname} joined from {address}")

                    send_message(
                        sock, "OK", "",
                        f"Welcome, {nickname}!"
                    )

                    broadcast(
                        "INFO", "",
                        f"{nickname} joined the chat.",
                        exclude=nickname
                    )
                    continue

                if command == "REGISTER":
                    send_message(
                        sock, "ERROR", "",
                        "You are already registered."
                    )
                    continue

                keep_running = handle_command(
                    sock, nickname, command, argument, payload
                )

                if not keep_running:
                    return

            # Reject an incomplete line that grows too large.
            if len(buffer) > MAX_LINE:
                send_message(
                    sock, "ERROR", "",
                    "Message too long."
                )
                break

    except (ConnectionResetError, BrokenPipeError):
        print(f"[!] Connection lost: {address}")

    except OSError as error:
        print(f"[!] Socket error for {address}: {error}")

    finally:
        remove_client(nickname, sock)

        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        sock.close()


def start_server(host, port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Allow quick restart after stopping the server.
    server.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    server.bind((host, port))
    server.listen(20)

    print("=" * 50)
    print("       MULTI-CLIENT TCP CHAT SERVER")
    print("=" * 50)
    print(f"Server listening on {host}:{port}")
    print("Press Ctrl+C to stop the server.")
    print("=" * 50)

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
        print("\n[!] Shutting down server...")

    finally:
        server.close()

        with clients_lock:
            connected = list(clients.values())

        for sock in connected:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            sock.close()

        print("[+] Server stopped.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Multi-client TCP chat server"
    )

    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host IP address"
    )

    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="TCP port number"
    )
    parser.add_argument(
        "--max-clients",
        type=int,
        default=MAX_CLIENTS,
        help="Maximum simultaneous registered clients"
    )

    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.max_clients < 1:
        parser.error("port must be 1-65535 and max-clients must be positive")
    MAX_CLIENTS = args.max_clients
    start_server(args.host, args.port)
