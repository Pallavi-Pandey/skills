# Chat Protocol Specification

## Format

Every message is one line of UTF-8 text sent over TCP:

```
CMD|ARG|PAYLOAD\n
```

- The newline `\n` marks the end of a message. The receiver buffers bytes until it finds one, because one `recv()` can return part of a message or several messages.
- Only the first two `|` characters are separators, so the payload may contain `|`.
- Unused fields are left empty, for example `USERS||`.
- A message can be up to 4096 bytes, not counting the newline.
- Nicknames use 1 to 20 letters, digits, `_` or `-`. `Ali` and `ali` count as the same name.

## Client to server

| Message | Typed by the user | Meaning |
|---|---|---|
| `NICK\|name\|` | Nickname prompt | Register. Must come before any other command except `QUIT` |
| `MSG\|\|text` | `text` | Send to everyone |
| `PRIV\|user\|text` | `/msg user text` | Send to one user |
| `USERS\|\|` | `/users` | Ask who is online |
| `QUIT\|\|` | `/quit` | Leave |

## Server to client

| Message | Meaning |
|---|---|
| `OK\|name\|text` | Nickname accepted |
| `MSG\|sender\|text` | Message to everyone (the sender receives it too) |
| `PRIV\|sender\|text` | Private message received |
| `SENT\|user\|text` | Your private message was passed on |
| `USERS\|count\|a,b,c` | Online users |
| `JOIN\|name\|` | A user joined |
| `LEAVE\|name\|reason` | A user left: `quit`, `connection lost` or `message too long` |
| `ERR\|code\|text` | A request failed |

## Error codes

| Code | Cause |
|---|---|
| `BAD_NICK` | The nickname breaks the rules above |
| `NICK_TAKEN` | Someone online already has the nickname |
| `ALREADY_REGISTERED` | A second `NICK` was sent |
| `NOT_REGISTERED` | Another command was sent before `NICK` |
| `NO_SUCH_USER` | The private message target is not online |
| `EMPTY` | The message has no text |
| `UNKNOWN_CMD` | The command does not exist |
| `TOO_LONG` | The message is over 4096 bytes. The server then closes the connection |

## Example

```
C: NICK|alice|
S: OK|alice|Welcome to the chat
S: JOIN|bob|
C: MSG||Hello
S: MSG|alice|Hello
C: PRIV|bob|Hi Bob
S: SENT|bob|Hi Bob
C: QUIT||
```

## Disconnects

- **Normal:** the client sends `QUIT` and the server closes the connection.
- **Abrupt:** `recv()` returns empty bytes or raises `ConnectionResetError`. The server removes the user and sends `LEAVE|name|connection lost` to everyone else.
