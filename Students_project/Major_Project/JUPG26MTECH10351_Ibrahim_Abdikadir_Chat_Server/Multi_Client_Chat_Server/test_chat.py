"""Automated tests for chat_server.py. Run: python3 test_chat.py"""
import os
import socket
import struct
import subprocess
import sys
import threading
import time

PORT = 5077
SERVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_server.py")


class Bot:
    """A minimal client that sends and checks raw protocol lines."""

    def __init__(self, nick=None):
        self.sock = socket.create_connection(("127.0.0.1", PORT), timeout=5)
        self.file = self.sock.makefile("rb")
        if nick:
            self.send(f"NICK|{nick}|")
            self.wait_for(f"OK|{nick}|")

    def send(self, line):
        self.sock.sendall((line + "\n").encode())

    def wait_for(self, start):
        while True:
            line = self.file.readline().decode().rstrip("\n")
            if line.startswith(start):
                return line
            assert line, f"connection closed while waiting for {start}"

    def crash(self):
        """Close with RST, like a program that is killed."""
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                             struct.pack("hh" if os.name == "nt" else "ii", 1, 0))
        self.file.close()
        self.sock.close()


def run_tests():
    bots = [Bot(f"user{i}") for i in range(15)]
    bots[0].send("USERS||")
    bots[0].wait_for("USERS|15|")
    print("PASS  15 clients online at once")

    bots[1].send("MSG||hello")
    for bot in bots:
        bot.wait_for("MSG|user1|hello")
    print("PASS  broadcast reaches every client")

    bots[2].send("PRIV|user3|secret")
    bots[3].wait_for("PRIV|user2|secret")
    print("PASS  private message")

    results = []

    def try_name():
        bot = Bot()
        bot.send("NICK|same|")
        results.append((bot.file.readline().decode(), bot))

    threads = [threading.Thread(target=try_name) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(line.startswith("OK|") for line, _ in results) == 1
    print("PASS  20 clients ask for one nickname, only 1 gets it")

    slow = Bot()
    for byte in b"NICK|slow|\n":
        slow.sock.sendall(bytes([byte]))
        time.sleep(0.01)
    slow.wait_for("OK|slow|")
    slow.sock.sendall(b"PRIV|user1|one\nPRIV|user1|two\n")
    slow.wait_for("SENT|user1|one")
    slow.wait_for("SENT|user1|two")
    print("PASS  split and joined messages")

    bots[5].crash()
    bots[0].wait_for("LEAVE|user5|connection lost")
    Bot("user5")
    print("PASS  crashed client removed, nickname free again")


if __name__ == "__main__":
    server = subprocess.Popen([sys.executable, SERVER, "--port", str(PORT)],
                              stdout=subprocess.DEVNULL)
    try:
        time.sleep(1)
        run_tests()
        print("All tests passed")
    finally:
        server.kill()
