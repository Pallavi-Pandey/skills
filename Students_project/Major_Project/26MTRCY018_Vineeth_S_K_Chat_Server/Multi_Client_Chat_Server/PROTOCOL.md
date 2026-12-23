# Multi-Client Chat Application Protocol

## 1. Overview

This project implements a text-based application-layer chat protocol over TCP.

TCP provides reliable, ordered byte-stream communication between the chat server and clients.

## 2. Message Format

Each message uses the following structure:

`COMMAND|ARGUMENT|PAYLOAD\n`

- **COMMAND:** Operation to perform.
- **ARGUMENT:** Nickname, target user, or other command argument.
- **PAYLOAD:** Message content or response text.
- **\n:** Newline delimiter indicating the end of a message.

Messages use UTF-8 encoding. Empty fields are allowed. Only the first two pipe characters are treated as separators.

Maximum message line size: 8192 bytes, excluding the newline.

## 3. Client-to-Server Commands

| Command | Example | Purpose |
|---|---|---|
| REGISTER | `REGISTER|Alice|` | Register nickname |
| BROADCAST | `BROADCAST||Hello everyone` | Send public message |
| PRIVATE | `PRIVATE|Bob|Hello Bob` | Send private message |
| USERS | `USERS||` | Request online users |
| QUIT | `QUIT||` | Disconnect |

## 4. Server-to-Client Commands

| Command | Example | Purpose |
|---|---|---|
| OK | `OK||Welcome, Alice!` | Registration success |
| ERROR | `ERROR||Nickname already taken.` | Error |
| MESSAGE | `MESSAGE|Alice|Hello` | Public message |
| PRIVATE | `PRIVATE|Alice|Hello Bob` | Private message |
| INFO | `INFO||Alice joined the chat.` | Notification |
| USERLIST | `USERLIST||Alice, Bob` | Online-user list |

## 5. Nickname Rules

- Nicknames must contain 1–20 characters.
- Allowed characters: letters, numbers, and underscores.
- Duplicate nicknames are rejected.
- Nicknames are case-sensitive.

## 6. Connection Lifecycle

1. Client establishes a TCP connection.
2. Client sends REGISTER.
3. Server validates nickname.
4. Server sends OK or ERROR.
5. Registered client sends chat commands.
6. Server delivers messages to recipients.
7. Client sends QUIT or disconnects.
8. Server removes the client and notifies other users.

## 7. Error Handling

The server handles:

- Duplicate nicknames.
- Invalid nickname formats.
- Unknown commands.
- Missing private-message recipients.
- Empty chat messages.
- Malformed protocol messages.
- Oversized protocol lines.
- Abrupt TCP disconnections.

## 8. Limitations

- Messages are not encrypted.
- Chat history is not stored.
- No user passwords or authentication.
- No database.
- Designed for educational use on trusted networks.
- Not hardened against slow or malicious network clients.