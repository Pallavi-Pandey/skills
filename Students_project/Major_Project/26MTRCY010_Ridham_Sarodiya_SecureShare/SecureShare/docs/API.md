# API reference

Base URL: `https://localhost:5443/api`. Protected endpoints require the HTTP header `Authorization: Bearer <access_token>`. JSON endpoints require `Content-Type: application/json`; uploads use `application/octet-stream`.

| Method | Route | Request / permission |
|---|---|---|
| POST | /register | JSON username/password; public, always viewer |
| POST | /login | JSON username/password; returns JWT |
| GET | /me | User/role/alias; any authenticated user |
| POST | /logout | Revoke all current tokens for current user |
| GET | /files | Only permitted file metadata |
| POST | /files?name=example.txt | Raw file data; admin/editor |
| GET | /files/{id}/download | Admin, owner or ACL grantee |
| GET | /files/{id}/sharing | Admin or editor-owner |
| POST | /files/{id}/sharing | JSON username; admin/editor-owner |
| DELETE | /files/{id}/sharing | JSON username; admin/editor-owner |
| DELETE | /files/{id} | Admin/editor-owner |
| GET | /users | Admin |
| PATCH | /users/{id}/role | JSON role; admin, cannot self-demote |
| POST | /users/{id}/unlock | Admin |
| GET | /audit | Admin organisation events; others personal masked reports |
| GET | /audit/verify | Admin; verifies at request start |
| GET | /alerts | Admin |

HTTP status: 200 success, 201 created, 400 unsafe or invalid input, 401 missing/invalid/expired/revoked token, 403 missing role permission, 404 inaccessible or unknown file, 409 username or file integrity conflict, 413 oversized request, 415 incorrect upload media type, 423 locked account, 503 audit integrity/persistence failure.

The browser supplies Authorization automatically. It keeps tokens only in volatile JavaScript memory, not browser local storage, cookies, or the database. A page reload signs out the browser locally; server-issued token expires after 15 minutes unless earlier revoked.
