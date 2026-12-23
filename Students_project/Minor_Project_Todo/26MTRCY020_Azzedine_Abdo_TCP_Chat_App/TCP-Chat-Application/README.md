# Multi-Client Chat Application Using TCP Sockets

## 1. Project Overview

This project implements a multi-client chat application using Python TCP sockets and threading.

The server allows multiple clients to connect and communicate simultaneously.

## 2. Technologies Used

- Python 3
- TCP Sockets
- Socket Programming
- Threading
- Wireshark
- UTF-8 Encoding

## 3. Main Features

- Multiple simultaneous client connections.
- Nickname registration.
- Duplicate nickname prevention.
- Public message broadcasting.
- Private messaging.
- Online users list.
- Join and leave notifications.
- Graceful client disconnection.
- TCP message framing using newline delimiters.

## 4. Project Structure

```text
TCP-Chat-Application/
│
├── chat_server.py
├── chat_client.py
├── protocol_specification.md
├── README.md
│
├── screenshots/
│   └── tcp_three_way_handshake.png
│
└── logs/
```

## 5. How to Run the Application

### Start the Server

```powershell
py chat_server.py
```

### Start a Client

Open another terminal and run:

```powershell
py chat_client.py
```

Enter a unique nickname when requested.

Repeat this process to connect multiple clients.

## 6. Available Commands

| Command | Function |
|---|---|
| `/users` | Display online users |
| `/msg <user> <message>` | Send a private message |
| `/quit` | Leave the chat |

## 7. Testing

The application was tested for:

- Multiple client connections.
- Ten concurrent clients.
- Duplicate nickname rejection.
- Public broadcasting.
- Private messaging.
- Online user listing.
- Client disconnection.
- TCP message framing.
- TCP Three-Way Handshake using Wireshark.

## 8. Conclusion

This project demonstrates fundamental distributed systems concepts through TCP client-server communication, concurrent processing, synchronization, and network protocol analysis.


## TCP Three-Way Handshake Analysis

Wireshark was used to capture and analyze TCP packets between the chat client and server.

The TCP connection was established using the Three-Way Handshake process:

1. **SYN:** The client sends a SYN packet to request a TCP connection.
2. **SYN-ACK:** The server responds with a SYN-ACK packet to accept the connection.
3. **ACK:** The client sends an ACK packet to confirm the connection.

The communication was captured using the loopback interface with the following Wireshark display filter:

`tcp.port == 5000`

**Result:** The TCP Three-Way Handshake was successfully captured and verified.

### Screenshot

File: `screenshots/tcp_three_way_handshake.png`