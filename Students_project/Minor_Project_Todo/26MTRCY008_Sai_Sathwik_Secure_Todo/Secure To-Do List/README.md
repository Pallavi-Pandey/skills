# Secure Distributed To-Do List Management System

A simple web-based to-do list manager with login, task management and built-in security tests.
Course project for Distributed Computing (25MTCSEDE52), M.Tech Cybersecurity, JAIN (Deemed-to-be University).

> **Note:** This is a front-end prototype. All data stays in one browser. Distributed features (server, shared database, syncing) are not implemented yet.

## Features
- Registration and login
- Add, edit and delete tasks with priority, due date, category and status
- Dashboard with task counts and recent tasks
- Security testing page and security logs
- Settings to change name or password
- Responsive layout with dark mode

## Tech stack
HTML, CSS, JavaScript, Web Crypto API and localStorage. No build step or installation.

## How to run
1. Clone or download this repository.
2. Open `secure-todo.html` in a modern browser.
3. Register an account (password: at least 8 characters, with a letter and a number).
4. Add a task from **Add Task** and manage it in **My Tasks**.

## Security measures
- Passwords stored as salted PBKDF2-SHA-256 hashes (100,000 iterations)
- User input escaped before display
- Input length limits
- 1-minute lockout after 5 failed logins (resets on page reload)
- Each user sees only their own tasks in the app

## Security tests
| Test | Expected result |
|---|---|
| Cross-site scripting | Payload is neutralised |
| Injection at login | Login rejected |
| Oversized input | Rejected |
| Weak password | Rejected |
| Brute-force lockout | Account locked |
| Access another user's tasks | No access through the app |

## Limitations
These checks run in the browser, so they do not protect against someone who has access to the device or its developer tools. A production version needs server-side authentication, a database and HTTPS.

## Future work
- Backend API with server-side access control
- Shared database and sync across devices
- Conflict handling for simultaneous edits

## Author
Name and USN: _add here_
Course faculty: Pallavi Pandey
