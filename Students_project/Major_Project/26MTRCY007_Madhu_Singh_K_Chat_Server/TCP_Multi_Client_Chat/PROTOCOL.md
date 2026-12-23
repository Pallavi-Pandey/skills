# Application Protocol Specification

Transport: TCP. Encoding: UTF-8. Framing: each message ends with newline (`\n`).
Fields are separated by `|`. Receivers buffer incoming bytes and process complete
lines; TCP does not preserve application message boundaries.

## Client to server
| Frame | Meaning |
|---|---|
| `JOIN|nickname` | Register nickname; first frame |
| `ALL|message` | Broadcast message |
| `PRIVATE|nickname|message` | Send private message |
| `USERS` | Request online user list |
| `QUIT` | Leave chat |

## Server to client
| Frame | Meaning |
|---|---|
| `OK|text` | Successful operation |
| `ERR|text` | Error response |
| `INFO|text` | Join/leave notification |
| `MSG|sender|message` | Broadcast message |
| `PRIVATE|sender|message` | Private message |
| `USERS|name1, name2` | Online users |

Nickname rules: 1–20 characters, non-empty, and cannot contain `|`. Nicknames
are case-sensitive. Duplicate names are rejected.
