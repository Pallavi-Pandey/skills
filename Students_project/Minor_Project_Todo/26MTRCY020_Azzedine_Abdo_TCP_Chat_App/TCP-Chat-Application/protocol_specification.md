# TCP Chat Application – Protocol Specification

## 1. Protocol Overview

The application uses TCP sockets to provide communication between multiple chat clients and one central server.

- Protocol: TCP
- IP Address: 127.0.0.1
- Port: 5000
- Message Encoding: UTF-8
- Message Delimiter: Newline (`\n`)
- Architecture: Client-Server
- Concurrency: Python Threading

## 2. Message Framing

The application uses newline-delimited messages.

Each message ends with a newline character (`\n`).

This allows the receiver to identify the end of each message because TCP does not preserve message boundaries.

## 3. Client Commands

| Command | Description |
|---|---|
| `/users` | Displays all connected users. |
| `/msg <user> <message>` | Sends a private message to a specific user. |
| `/quit` | Disconnects the client from the server. |
| Normal text | Broadcasts a message to other connected clients. |

## 4. Server Responses

| Response | Description |
|---|---|
| `Welcome <nickname>!` | Confirms successful registration. |
| `ERROR: Nickname already taken.` | Rejects a duplicate nickname. |
| `Online users:` | Displays connected users. |
| `Private message sent.` | Confirms private message delivery attempt. |
| `[SERVER] <nickname> joined the chat!` | Announces a new user. |
| `[SERVER] <nickname> left the chat!` | Announces a disconnected user. |

## 5. Connection Management

1. The client connects to the server using TCP.
2. The server requests a nickname.
3. The server checks whether the nickname is available.
4. The server registers the client.
5. A separate thread handles each connected client.
6. The server removes the client when the connection closes.

## 6. Concurrency and Synchronization

The server uses Python threading to handle multiple clients simultaneously.

A `threading.Lock` protects the shared client dictionary during registration, removal, and access.

## 7. Error Handling

The application handles:

- Empty nicknames.
- Duplicate nicknames.
- Unknown private-message recipients.
- Unexpected client disconnections.
- Socket connection errors.

## 8. Network Testing

Wireshark was used to capture TCP traffic on the loopback interface.

Display Filter:

`tcp.port == 5000`

The TCP Three-Way Handshake was observed:

1. SYN
2. SYN-ACK
3. ACK

## 9. Conclusion

The protocol provides basic multi-client communication using TCP sockets, threading, nickname registration, broadcasting, private messaging, and user management.