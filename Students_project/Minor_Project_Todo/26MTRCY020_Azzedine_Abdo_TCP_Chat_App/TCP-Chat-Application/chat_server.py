
import socket
import threading

HOST = "127.0.0.1"
PORT = 5000

clients = {}
clients_lock = threading.Lock()


def send_message(conn, message):
    conn.sendall((message + "\n").encode("utf-8"))


def broadcast(message, sender=None):
    with clients_lock:
        recipients = [
            conn for conn in clients.values()
            if conn != sender
        ]

    for conn in recipients:
        try:
            send_message(conn, message)
        except OSError:
            pass


def handle_client(conn, addr):
    nickname = None
    registered = False

    # Each client has its own receive buffer.
    buffer = b""

    try:
        send_message(conn, "Enter your nickname:")

        while b"\n" not in buffer:
            data = conn.recv(1024)
            if not data:
                return
            buffer += data

        line, buffer = buffer.split(b"\n", 1)
        nickname = line.decode("utf-8").strip()

        if not nickname:
            send_message(conn, "ERROR: Empty nickname.")
            return

        with clients_lock:
            if nickname in clients:
                send_message(conn, "ERROR: Nickname already taken.")
                return

            clients[nickname] = conn
            registered = True

        send_message(conn, f"Welcome {nickname}!")
        print(f"[JOIN] {nickname} connected.")
        broadcast(f"[SERVER] {nickname} joined the chat!", conn)

        while True:
            if b"\n" not in buffer:
                data = conn.recv(4096)
                if not data:
                    break
                buffer += data
                continue

            line, buffer = buffer.split(b"\n", 1)
            message = line.decode("utf-8").strip()

            if not message:
                continue

            if message == "/quit":
                break

            elif message == "/users":
                with clients_lock:
                    users = list(clients.keys())

                send_message(
                    conn,
                    "Online users: " + ", ".join(users)
                )

            elif message.startswith("/msg "):
                parts = message.split(" ", 2)

                if len(parts) < 3:
                    send_message(
                        conn,
                        "Usage: /msg <user> <message>"
                    )
                    continue

                target = parts[1]
                private_text = parts[2]

                with clients_lock:
                    target_conn = clients.get(target)

                if target_conn:
                    try:
                        send_message(
                            target_conn,
                            f"[PRIVATE from {nickname}] {private_text}"
                        )
                        send_message(conn, "Private message sent.")
                    except OSError:
                        send_message(conn, "ERROR: User unavailable.")
                else:
                    send_message(conn, "ERROR: User not found.")

            else:
                broadcast(f"{nickname}: {message}", conn)

    except (ConnectionResetError, OSError) as error:
        print(f"[DISCONNECTED] {addr}: {error}")

    finally:
        if registered:
            with clients_lock:
                if clients.get(nickname) is conn:
                    del clients[nickname]

            print(f"[LEAVE] {nickname} left.")
            broadcast(f"[SERVER] {nickname} left the chat!")

        conn.close()


server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((HOST, PORT))
server.listen(10)

print(f"[SERVER] Running on {HOST}:{PORT}")

try:
    while True:
        conn, addr = server.accept()

        thread = threading.Thread(
            target=handle_client,
            args=(conn, addr),
            daemon=True
        )
        thread.start()

except KeyboardInterrupt:
    print("\n[SERVER] Shutting down.")

finally:
    server.close()
