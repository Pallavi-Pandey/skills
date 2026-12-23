
import socket
import threading
import argparse

MAX_LINE = 8192


def send_message(sock, command, argument="", payload=""):
    message = f"{command}|{argument}|{payload}\n"
    sock.sendall(message.encode("utf-8"))


def receive_messages(sock, stop_event):
    """Receive and display server messages."""
    buffer = b""

    try:
        while not stop_event.is_set():
            data = sock.recv(4096)

            if not data:
                print("\n[!] Server disconnected.")
                break

            buffer += data

            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)

                if len(raw_line) > MAX_LINE:
                    print("\n[ERROR] Server message too long.")
                    return

                try:
                    line = raw_line.decode("utf-8").rstrip("\r")
                except UnicodeDecodeError:
                    print("\n[ERROR] Invalid server message.")
                    return

                parts = line.split("|", 2)

                if len(parts) != 3:
                    print("\n[ERROR] Malformed server response.")
                    continue

                command, argument, payload = parts

                if command == "MESSAGE":
                    print(f"\n[{argument}]: {payload}")

                elif command == "PRIVATE":
                    print(f"\n[Private from {argument}]: {payload}")

                elif command == "USERLIST":
                    print(f"\n[Online users]: {payload}")

                elif command == "INFO":
                    print(f"\n[INFO] {payload}")

                elif command == "ERROR":
                    print(f"\n[ERROR] {payload}")

                elif command == "OK":
                    print(f"\n[SUCCESS] {payload}")

                else:
                    print(f"\n[SERVER] {line}")

                print("> ", end="", flush=True)

            if len(buffer) > MAX_LINE:
                print("\n[ERROR] Server message too long.")
                break

    except (ConnectionResetError, OSError):
        if not stop_event.is_set():
            print("\n[!] Connection to server lost.")

    finally:
        stop_event.set()


def start_client(host, port):
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    stop_event = threading.Event()

    try:
        client.connect((host, port))
        print(f"[+] Connected to {host}:{port}")

        nickname = input("Enter your nickname: ").strip()

        if not nickname:
            print("[ERROR] Nickname cannot be empty.")
            return

        send_message(client, "REGISTER", nickname)

        # Read the registration response before starting chat.
        # A byte-by-byte read here avoids consuming later messages.
        response = b""

        while not response.endswith(b"\n"):
            chunk = client.recv(1)

            if not chunk:
                print("[ERROR] Server disconnected.")
                return

            response += chunk

            if len(response) > MAX_LINE:
                print("[ERROR] Registration response too long.")
                return

        parts = response.decode("utf-8").strip().split("|", 2)

        if len(parts) != 3:
            print("[ERROR] Invalid registration response.")
            return

        command, argument, payload = parts

        if command != "OK":
            print(f"[ERROR] {payload}")
            return

        print(f"[SUCCESS] {payload}")

        receiver = threading.Thread(
            target=receive_messages,
            args=(client, stop_event),
            daemon=True
        )
        receiver.start()

        print("\nAvailable commands:")
        print("  /help                  Show available commands")
        print("  /users                 Show online users")
        print("  /msg <user> <message>  Send private message")
        print("  /quit                  Leave the chat")
        print("  Any other text         Broadcast message")
        print("-" * 50)

        while not stop_event.is_set():
            try:
                text = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[INFO] Leaving chat...")
                try:
                    send_message(client, "QUIT")
                except OSError:
                    pass
                break

            if not text:
                continue

            try:
                if text == "/quit":
                    send_message(client, "QUIT")
                    break

                elif text == "/help":
                    print("Commands: /help, /users, /msg <user> <message>, /quit")
                    print("Any other text is sent to everyone.")
                    continue

                elif text == "/users":
                    send_message(client, "USERS")

                elif text.startswith("/msg"):
                    parts = text.split(" ", 2)

                    if len(parts) < 3 or not parts[1] or not parts[2].strip():
                        print("[ERROR] Usage: /msg <user> <message>")
                        continue

                    target = parts[1]
                    message = parts[2]

                    send_message(
                        client, "PRIVATE", target, message
                    )

                elif text.startswith("/"):
                    print("[ERROR] Unknown command.")

                else:
                    send_message(
                        client, "BROADCAST", "", text
                    )

            except OSError:
                print("[ERROR] Could not send message.")
                break

    except ConnectionRefusedError:
        print("[ERROR] Connection refused.")
        print("Make sure the server is running.")

    except OSError as error:
        print(f"[ERROR] {error}")

    finally:
        stop_event.set()

        try:
            client.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        client.close()
        print("[INFO] Client closed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="TCP chat client"
    )

    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Server IP address"
    )

    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Server port"
    )

    args = parser.parse_args()
    start_client(args.host, args.port)
