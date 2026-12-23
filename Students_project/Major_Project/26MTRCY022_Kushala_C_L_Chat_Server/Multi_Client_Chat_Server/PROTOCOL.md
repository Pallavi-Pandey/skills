# Multi-Client Chat Application Protocol

## Overview
A text-based application-layer protocol operating over TCP. TCP supplies reliable,
ordered byte-stream delivery; newline framing separates application messages.

## Frame format
`COMMAND|ARGUMENT|PAYLOAD\\n`

Frames are UTF-8, allow empty fields, and split only at the first two pipe
characters so message payloads may contain additional `|` characters. Maximum
line size is 8192 bytes excluding the newline.

## Client commands
| Command | Purpose |
|---|---|
| `REGISTER|nickname|` | Register a nickname |
| `BROADCAST||message` | Send a public message |
| `PRIVATE|nickname|message` | Send a private message |
| `USERS||` | Request online users |
| `QUIT||` | Disconnect |

## Server responses
`OK`, `ERROR`, `MESSAGE`, `PRIVATE`, `INFO`, and `USERLIST` are used for
registration results, errors, public/private messages, notifications, and
online-user listings respectively.

## Validation and concurrency
Nicknames contain 1-20 letters, digits, or underscores. Names are unique without
case sensitivity. The server has a configurable connection limit (default 50).
A shared registry lock protects client membership; a per-socket send lock prevents
two threads from interleaving bytes in the same TCP stream. Network writes occur
outside the registry lock.

## Lifecycle and limitations
A client connects, registers, exchanges commands, and exits using QUIT or by
closing the socket. The server removes disconnected clients and broadcasts a
departure notice. This educational version does not encrypt traffic, persist
history, or authenticate users; use only on a trusted network.
