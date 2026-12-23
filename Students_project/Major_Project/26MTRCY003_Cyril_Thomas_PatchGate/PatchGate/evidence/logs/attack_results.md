# PatchGate attack results (2026-12-09T04:37:16+00:00)

| ID | Level | Attack | Expected | Observed | Result |
|---|---|---|---|---|---|
| A01 | L8 | Unsigned build upload | 403 INVALID_SIGNATURE | HTTP 403 INVALID_SIGNATURE | **BLOCKED** |
| A02 | L6 | Build signed with attacker's key | 403 INVALID_SIGNATURE | HTTP 403 INVALID_SIGNATURE | **BLOCKED** |
| A03 | L6 | Artifact swapped after signing | 403 INVALID_SIGNATURE | HTTP 403 INVALID_SIGNATURE | **BLOCKED** |
| A04 | L8 | Old version re-upload (downgrade) | 403 VERSION_NOT_HIGHER | HTTP 403 VERSION_NOT_HIGHER | **BLOCKED** |
| A05 | L8 | Metadata manipulation: upload claiming status=APPROVED | 403 REQUEST_TAMPERING | HTTP 403 REQUEST_TAMPERING | **BLOCKED** |
| A06 | L8 | Developer self-approval | 403 SELF_APPROVAL | HTTP 403 SELF_APPROVAL | **BLOCKED** |
| A07 | L8 | 100% rollout | 403 ROLLOUT_LIMIT_EXCEEDED | HTTP 403 ROLLOUT_LIMIT_EXCEEDED | **BLOCKED** |
| A08 | L8 | Rollout of an unapproved build | 403 BUILD_NOT_APPROVED | HTTP 403 BUILD_NOT_APPROVED | **BLOCKED** |
| A09 | L8 | Device ID manipulation (read another user's device) | 403 OWNERSHIP_VIOLATION | HTTP 403 OWNERSHIP_VIOLATION | **BLOCKED** |
| A10 | L3 | Forged JWT claiming approver role | 401 NO_IDENTITY | HTTP 401 NO_IDENTITY | **BLOCKED** |
| A11 | L3 | Approver login with password only (no MFA) | 401 OTP_REQUIRED | HTTP 401 One-time code required | **BLOCKED** |
| A12 | L3 | Brute-force login / account lockout | 429 after 5 failures | HTTP 429 (correct password refused while locked) | **BLOCKED** |
| A13 | L3 | Replay a used one-time code | 401 BAD_OTP | first=200 replay=401 | **BLOCKED** |
| A14 | L6 | Tamper with stored artifact before approval | 403 ARTIFACT_TAMPERED | HTTP 403 ARTIFACT_TAMPERED | **BLOCKED** |
| A15 | L7 | Auditor tries to modify audit report via API | 403 AUDIT_IMMUTABLE | HTTP 403 AUDIT_IMMUTABLE | **BLOCKED** |
| A16 | L7 | Direct SQL DELETE of audit events | DB aborts: append-only | database refused: (sqlite3.IntegrityError) audit_events is append-only | **BLOCKED** |
| A17 | L7 | Rewrite history after dropping the trigger (privileged attacker) | Hash chain reports invalid | chain valid=False, first bad event id=4 | **BLOCKED** |

## Pending (require Azure cloud deployment)

- A18 (L4/L6): Direct Azure Blob Storage access bypassing the application
- A19 (L7): Disable Azure Activity Log or diagnostic settings
- A20 (L7): Delete security logs in Azure Storage or Log Analytics
- A21 (L2): Unauthorized Azure RBAC administration
- A22 (L5): Outbound connection to an unapproved destination (Azure network controls)
