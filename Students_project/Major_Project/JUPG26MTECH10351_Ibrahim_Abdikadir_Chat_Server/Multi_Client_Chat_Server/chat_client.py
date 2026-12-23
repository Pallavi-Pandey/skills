"""Chat client. The main thread reads the keyboard, a second thread receives.

Usage: python3 chat_client.py [--host 127.0.0.1] [--port 5000]
"""
import argparse
import os
import socket
import threading

HELP = """Commands:
  <text>              send to everyone
  /msg <user> <text>  send a private message
  /users              show who is online
  /help               show this help
  /quit               leave the chat"""


def send(sock, cmd, arg="", payload=""):
    sock.sendall(f"{cmd}|{arg}|{payload}\n".encode("utf-8"))


def read_messages(sock):
    """Yield (cmd, arg, payload). Buffers bytes until a full line arrives."""
    buffer = b""
    while True:
        data = sock.recv(1024)
        if not data:
            return
        buffer += data
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            parts = line.decode("utf-8", errors="replace").split("|", 2)
            yield tuple((parts + ["", ""])[:3])


def show(cmd, arg, payload):
    if cmd == "MSG":
        print(f"{arg}: {payload}")
    elif cmd == "PRIV":
        print(f"[private from {arg}] {payload}")
    elif cmd == "SENT":
        print(f"[private to {arg}] {payload}")
    elif cmd == "JOIN":
        print(f"*** {arg} joined")
    elif cmd == "LEAVE":
        print(f"*** {arg} left ({payload})")
    elif cmd == "USERS":
        print(f"Online ({arg}): {payload.replace(',', ', ')}")
    elif cmd == "ERR":
        print(f"Error: {payload}")


def register(sock, messages):
    """Ask for a nickname until the server accepts one."""
    while True:
        nick = input("Nickname: ").strip()
        if "|" in nick:
            print("Error: the nickname cannot contain |")
            continue
        send(sock, "NICK", nick)
        cmd, arg, payload = next(messages, ("", "", ""))
        if cmd == "OK":
            print(f"{payload}, {arg}! Type /help for commands.")
            return
        if cmd == "":
            raise ConnectionError("server closed the connection")
        show(cmd, arg, payload)


def receive_loop(messages, leaving):
    try:
        for message in messages:
            show(*message)
    except OSError:
        pass
    if not leaving.is_set():
        print("Connection to the server was lost.", flush=True)
        os._exit(1)      # the main thread is stuck in input(), so exit here


def keyboard_loop(sock):
    while True:
        text = input().strip()
        if not text:
            continue
        if text == "/quit":
            return
        if text == "/users":
            send(sock, "USERS")
        elif text == "/help":
            print(HELP)
        elif text.split()[0] == "/msg":
            parts = text.split(maxsplit=2)
            if len(parts) < 3 or "|" in parts[1]:
                print("Usage: /msg <user> <text>")
            else:
                send(sock, "PRIV", parts[1], parts[2])
        elif text.startswith("/"):
            print("Unknown command. Type /help")
        else:
            send(sock, "MSG", "", text)


def main():
    parser = argparse.ArgumentParser(description="TCP chat client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()

    try:
        sock = socket.create_connection((args.host, args.port), timeout=10)
    except OSError as error:
        raise SystemExit(f"Cannot connect to {args.host}:{args.port}: {error}")
    sock.settimeout(None)

    leaving = threading.Event()
    try:
        messages = read_messages(sock)
        register(sock, messages)
        threading.Thread(target=receive_loop, args=(messages, leaving),
                         daemon=True).start()
        keyboard_loop(sock)
        leaving.set()
        send(sock, "QUIT")
    except (KeyboardInterrupt, EOFError):
        leaving.set()                    # leave without QUIT
    except OSError as error:
        print(f"Connection error: {error}")
    finally:
        sock.close()
    print("Goodbye")


if __name__ == "__main__":
    main()
