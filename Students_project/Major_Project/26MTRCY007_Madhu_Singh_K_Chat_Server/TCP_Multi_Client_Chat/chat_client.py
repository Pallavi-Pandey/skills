#!/usr/bin/env python3
"""Terminal client for the multi-client TCP chat application."""
import argparse
import socket
import threading


def receive_loop(sock, stop_event):
    buffer = ""
    try:
        while not stop_event.is_set():
            data = sock.recv(4096)
            if not data:
                print("\n[Server disconnected]")
                stop_event.set()
                return
            buffer += data.decode("utf-8", errors="replace")
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.rstrip("\r")
                if line.startswith("MSG|"):
                    _, sender, message = line.split("|", 2)
                    print(f"\n{sender}: {message}", flush=True)
                elif line.startswith("PRIVATE|"):
                    _, sender, message = line.split("|", 2)
                    print(f"\n[Private from {sender}]: {message}", flush=True)
                elif line.startswith("INFO|"):
                    print(f"\n* {line[5:]}", flush=True)
                elif line.startswith("USERS|"):
                    print(f"\nOnline users: {line[6:] or '(none)'}", flush=True)
                elif line.startswith("ERR|"):
                    print(f"\n[Error] {line[4:]}", flush=True)
                elif line.startswith("OK|"):
                    print(f"\n{line[3:]}", flush=True)
                else:
                    print(f"\n{line}", flush=True)
    except (ConnectionResetError, OSError):
        if not stop_event.is_set():
            print("\n[Connection lost]", flush=True)
        stop_event.set()


def main():
    parser = argparse.ArgumentParser(description="TCP chat client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()

    nickname = input("Choose a nickname: ").strip()
    if not nickname or "|" in nickname or len(nickname) > 20:
        print("Nickname must be 1-20 characters and cannot contain |.")
        return

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    stop_event = threading.Event()
    try:
        sock.connect((args.host, args.port))
        sock.sendall(f"JOIN|{nickname}\n".encode("utf-8"))

        # Receive the registration response before launching the reader thread.
        initial = b""
        while b"\n" not in initial:
            part = sock.recv(4096)
            if not part:
                print("Server closed the connection.")
                return
            initial += part
        first, extra = initial.split(b"\n", 1)
        first = first.decode("utf-8", errors="replace")
        if first.startswith("ERR|"):
            print("Could not join:", first[4:])
            return
        print(first[3:] if first.startswith("OK|") else first)

        # Start the receiver; any extra bytes are preserved for it.
        receiver = threading.Thread(target=receive_loop, args=(sock, stop_event), daemon=True)
        receiver.start()
        if extra:
            # Rare case: process any complete frames that arrived with the welcome.
            text = extra.decode("utf-8", errors="replace")
            for line in text.splitlines():
                if line.startswith("INFO|"):
                    print("* " + line[5:])

        print("Commands: /users, /msg <user> <text>, /quit")
        print("Type any other text to broadcast.")
        while not stop_event.is_set():
            try:
                message = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                message = "/quit"
            if not message:
                continue
            if message == "/quit":
                sock.sendall(b"QUIT\n")
                break
            if message == "/users":
                sock.sendall(b"USERS\n")
            elif message.startswith("/msg "):
                parts = message.split(" ", 2)
                if len(parts) != 3 or not parts[1] or not parts[2]:
                    print("Usage: /msg <user> <text>")
                else:
                    sock.sendall(f"PRIVATE|{parts[1]}|{parts[2]}\n".encode("utf-8"))
            else:
                sock.sendall(f"ALL|{message}\n".encode("utf-8"))
    except (ConnectionRefusedError, OSError) as exc:
        print("Could not connect:", exc)
    finally:
        stop_event.set()
        try:
            sock.close()
        except OSError:
            pass


if __name__ == "__main__":
    main()
