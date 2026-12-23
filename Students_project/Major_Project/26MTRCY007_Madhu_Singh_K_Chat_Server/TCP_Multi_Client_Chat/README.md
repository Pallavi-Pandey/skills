# TCP Multi-Client Chat Application

A beginner-friendly terminal chat system built with Python `socket` and `threading`.

## Requirements
- Python 3.8 or newer
- No third-party packages

## Run
Open a terminal in this folder and start the server:

```bash
python chat_server.py
```

Open another terminal for each client:

```bash
python chat_client.py
```

Default address: `127.0.0.1:5000`. To configure it:

```bash
python chat_server.py --host 127.0.0.1 --port 5000
python chat_client.py --host 127.0.0.1 --port 5000
```

To accept clients from other computers on a trusted LAN, start the server with
`--host 0.0.0.0`, then use the server computer's LAN IP in the client command.

## Client commands
- Type a normal message and press Enter: broadcast to all users.
- `/msg Bob Hello Bob`: private message to Bob.
- `/users`: display online users.
- `/quit`: disconnect cleanly.

## Implementation
- TCP server uses `bind()`, `listen()`, and `accept()`.
- One handler thread is created for every accepted client.
- Shared `nickname -> connection` dictionary is protected by `threading.Lock`.
- Newline-delimited frames are buffered because TCP is a byte stream; one `recv()`
  is not assumed to equal one complete message.
- `recv()` returning empty bytes and connection errors trigger client cleanup.
- Per-client send locks prevent concurrent writes from interleaving.

## TCP/IP layer mapping
| Layer | Role in this project |
|---|---|
| Application | Chat commands and replies: JOIN, ALL, PRIVATE, USERS, QUIT |
| Transport | TCP provides reliable, ordered byte-stream delivery |
| Internet | IP addressing routes packets between client and server |
| Network Access | Loopback, Ethernet or Wi-Fi carries link-layer frames |

## Wireshark
1. Start server and client.
2. Capture on Loopback / Npcap Loopback Adapter.
3. Use display filter `tcp.port == 5000`.
4. Locate SYN, SYN-ACK, ACK packets (TCP three-way handshake).
5. Save your own screenshot as `output/wireshark_handshake.png`.

## Test cases
- Different nicknames connect.
- Duplicate nickname is rejected.
- Broadcast reaches other clients.
- Private message reaches only its target.
- `/users` returns connected nicknames.
- `/quit` and abrupt disconnect remove the nickname.
