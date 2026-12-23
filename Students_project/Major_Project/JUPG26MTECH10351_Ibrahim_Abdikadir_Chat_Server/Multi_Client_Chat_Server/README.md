# Multi-Client Chat Server over TCP Sockets

Distributed Computing (25MTCSEDE52) project, M.Tech Cybersecurity, Semester I, JAIN (Deemed-to-be University).

**Student:** Ibrahim Abdikadir (26MTRCY024)
**Course faculty:** Pallavi Pandey

A chat system in Python where one server handles many clients at the same time over TCP. Users pick a unique nickname, chat with everyone or send private messages, and the server keeps running when a client disconnects without warning.

## Features

- One server thread per client
- Unique nicknames (`Ali` and `ali` count as the same)
- Broadcast messages, private messages (`/msg <user> <text>`), user list (`/users`) and `/quit`
- Join and leave notifications
- Text protocol `CMD|ARG|PAYLOAD\n`, framed by newlines
- Shared client list protected by a `threading.Lock`
- Detects sudden disconnects (Ctrl+C or crash) and removes the user

## Requirements

Python 3.8 or newer. No extra packages are needed.

## How to run

Start the server:

```bash
python3 chat_server.py
```

In a new terminal for each user, start a client:

```bash
python3 chat_client.py
```

Then enter a nickname and chat.

| Command | Action |
|---|---|
| `<text>` | Send to everyone |
| `/msg <user> <text>` | Send a private message |
| `/users` | Show who is online |
| `/help` | Show the commands |
| `/quit` | Leave the chat |

**On several computers:** start the server with `python3 chat_server.py --host 0.0.0.0 --port 5000`. Then connect each client with `python3 chat_client.py --host <server-ip>`.

## Tests

```bash
python3 test_chat.py
```

The tests check 15 clients online at once, broadcast and private messages, 20 clients asking for the same nickname at the same moment, messages split or joined in transit, and a crashed client being removed.

## Files

| File | Description |
|---|---|
| `chat_server.py` | Server |
| `chat_client.py` | Client |
| `test_chat.py` | Automatic tests |
| `PROTOCOL.md` | Protocol specification |
| `TCP_IP_LAYERS.md` | How the program maps to the TCP/IP layers |
| `requirements.txt` | Requirements (standard library only) |

The project report (`../Project_Report.pdf`) and the demo video (`../Demo_Video.mp4`) are in the folder above this one.
