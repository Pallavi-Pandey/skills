# How the Chat Program Maps to the TCP/IP Layers

| Layer | In this project | Handled by |
|---|---|---|
| Application | The `CMD\|ARG\|PAYLOAD\n` protocol, nicknames and commands | `chat_server.py` and `chat_client.py` |
| Transport | TCP (`SOCK_STREAM`). Server port 5000, and a temporary port for each client | Operating system |
| Internet | IPv4 (`AF_INET`). Address 127.0.0.1 when testing on one computer | Operating system |
| Network Access | The loopback interface, or Ethernet/Wi-Fi between two computers | Operating system, driver and network card |

## What happens when a user sends "Hello"

1. **Application:** the client builds `MSG||Hello\n` and passes it to `sendall()`.
2. **Transport:** TCP adds the ports, sequence number and checksum.
3. **Internet:** IP adds the source and destination addresses.
4. **Network Access:** the packet is sent out. On loopback it never leaves the computer.
5. The server's system removes each header in reverse order, and `recv()` returns the bytes.

## Socket calls and TCP

| Call | What TCP does |
|---|---|
| `bind()` and `listen()` | Reserves the port and waits for connections |
| `connect()` in the client | Starts the handshake: SYN, SYN-ACK, ACK |
| `accept()` in the server | Returns a new socket for a connection that has completed the handshake |
| `sendall()` and `recv()` | Move bytes in order. Lost data is sent again |
| `close()` | Normally ends the connection with FIN. A crash can cause RST instead |

TCP delivers a stream of bytes and does not keep message boundaries. That is why the application protocol needs the newline delimiter.

Each client is identified by its own IP address and port, so the server can use port 5000 for all of them at the same time.
