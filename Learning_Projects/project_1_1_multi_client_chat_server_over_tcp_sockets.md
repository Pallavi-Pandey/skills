# Project 1.1: Multi-Client Chat Server over TCP Sockets

> **Module 1 — Introduction to Distributed Systems**

**Level:** Beginner | **Time:** 6–8 hours | **Stack:** Python `socket`, `threading`

**Problem Statement**
Build a chat system in which one server accepts connections from many clients at the same time. Clients join with a nickname, send messages to everyone or to one user, and see who is online. The server must keep running when a client disconnects without warning.

**Features**
- Nickname registration that rejects duplicate names.
- Broadcast messages, private messages (`/msg <user> <text>`), a user list (`/users`), and `/quit`.
- Join and leave notifications sent to all clients.
- A simple text-based application protocol on top of TCP (for example `CMD|ARG|PAYLOAD\n`).
- One server thread per client.

**Requirements**
- Support at least 10 clients at once on a configurable host and port.
- Protect the shared client list with a lock, so there are no race conditions.
- Frame messages with a delimiter or a length prefix; never assume one `recv()` returns one whole message.
- Detect an abrupt client disconnect (Ctrl+C) and remove that client from the user list.

**Steps**
1. Design the message format and write it down as a short protocol specification.
2. Write a server that calls `bind`, `listen` and `accept`, then starts a thread per client.
3. Keep a `nickname -> socket` dictionary guarded by a `threading.Lock`.
4. Write a client with two threads: one reads keyboard input, the other receives from the server.
5. Add the commands and their error replies.
6. Handle `ConnectionResetError` and an empty `recv()` for dead clients.
7. Test with 3–5 terminals, then capture the traffic in Wireshark on the loopback interface.

**Deliverables:** `chat_server.py`, `chat_client.py`, the protocol specification, a Wireshark screenshot of the TCP handshake, and a note mapping the program to the TCP/IP layers.

**Concepts:** Layered protocols, the TCP/IP suite, the client-server model, threads — [Lab 03](../module_1/labs/lab_03_tcp_ip_sockets/README.md), [Lab 04](../module_1/labs/lab_04_client_server/README.md), [Lab 06](../module_1/labs/lab_06_processes_threads/README.md)
