
import socket
import threading

HOST = "127.0.0.1"
PORT = 5000


def receive_line(reader):
    line = reader.readline()

    if not line:
        return None

    return line.decode("utf-8").rstrip("\n")


def receive_messages(reader):
    while True:
        try:
            message = receive_line(reader)

            if message is None:
                print("\n[SERVER] Connection closed.")
                break

            print(message, flush=True)

        except OSError:
            break


client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((HOST, PORT))

reader = client.makefile("rb")

prompt = receive_line(reader)

if prompt is None:
    client.close()
    raise SystemExit

nickname = input(prompt + " ")
client.sendall((nickname + "\n").encode("utf-8"))

response = receive_line(reader)

if response is None:
    client.close()
    raise SystemExit

print(response)

if "ERROR:" in response:
    reader.close()
    client.close()
    raise SystemExit

receiver = threading.Thread(
    target=receive_messages,
    args=(reader,),
    daemon=True
)

receiver.start()

print("Commands: /users, /msg <user> <message>, /quit")

try:
    while True:
        message = input()

        client.sendall((message + "\n").encode("utf-8"))

        if message == "/quit":
            break

except (KeyboardInterrupt, EOFError, OSError):
    pass

finally:
    try:
        reader.close()
    except OSError:
        pass

    client.close()
    print("Disconnected.")
