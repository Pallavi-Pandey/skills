"""Central authorization engine.

Pure function: evaluate(PolicyRequest) -> Decision. No I/O, so it is trivially testable.
Order of evaluation:
  1. explicit denies (identity, account state, tampering, self-approval, ownership)
  2. role authorization (+ MFA requirement)
  3. resource / approval state checks
  4. ALLOW   (anything not explicitly allowed is DENIED)
"""
import math
import re
from dataclasses import dataclass
from typing import Optional, Tuple

DEVELOPER, APPROVER, APP_USER, AUDITOR = "developer", "approver", "app_user", "auditor"
ROLES = {DEVELOPER, APPROVER, APP_USER, AUDITOR}
MFA_REQUIRED_ROLES = {APPROVER}

PENDING, APPROVED, REJECTED = "PENDING", "APPROVED", "REJECTED"
MAX_ROLLOUT_PERCENT = 10.0

ROLE_PERMISSIONS = {
    DEVELOPER: {"build.upload", "build.read"},
    APPROVER: {"build.read", "build.approve", "build.reject", "rollout.create", "rollout.read"},
    APP_USER: {"device.read", "device.list", "device.register"},
    AUDITOR: {"audit.read"},
}
KNOWN_ACTIONS = {a for perms in ROLE_PERMISSIONS.values() for a in perms} | {"audit.modify"}

_VERSION_RE = re.compile(r"(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})")


def parse_version(value) -> Optional[Tuple[int, int, int]]:
    """Strict MAJOR.MINOR.PATCH. Returns None for anything else."""
    if not isinstance(value, str):
        return None
    m = _VERSION_RE.fullmatch(value)
    return tuple(int(x) for x in m.groups()) if m else None


@dataclass(frozen=True)
class Decision:
    allowed: bool
    code: str
    reason: str
    http_status: int = 403


def _deny(code: str, reason: str, status: int = 403) -> Decision:
    return Decision(False, code, reason, status)


_ALLOW = Decision(True, "ALLOW", "Request satisfies all policy rules", 200)


@dataclass
class PolicyRequest:
    action: str
    # identity
    actor_id: Optional[int] = None
    actor_role: Optional[str] = None
    actor_active: bool = False
    actor_mfa_verified: bool = False
    identity_error: Optional[str] = None
    token_tampered: bool = False
    tampered_fields: Tuple[str, ...] = ()
    # build upload
    signature_valid: Optional[bool] = None
    submitted_version: Optional[str] = None
    current_version: Optional[str] = None
    # build / approval / rollout
    build_status: Optional[str] = None  # None => build does not exist
    build_uploader_id: Optional[int] = None
    artifact_intact: Optional[bool] = None
    rollout_percentage: Optional[float] = None
    # device
    resource_owner_id: Optional[int] = None


def evaluate(r: PolicyRequest) -> Decision:
    a = r.action

    # ---- 1. explicit denies ------------------------------------------------
    if r.actor_id is None or r.identity_error:
        return _deny("NO_IDENTITY", r.identity_error or "Authentication required", 401)
    if not r.actor_active:
        return _deny("ACCOUNT_INACTIVE", "Account is inactive")
    if r.token_tampered:
        return _deny("TOKEN_TAMPERING", "Token claims do not match the account's role")
    if r.actor_role not in ROLES:
        return _deny("UNKNOWN_ROLE", "Unknown role")
    if a == "audit.modify":
        return _deny("AUDIT_IMMUTABLE", "Audit records cannot be modified through the application")
    if a not in KNOWN_ACTIONS:
        return _deny("UNKNOWN_ACTION", "Action is not recognised (default deny)")
    if r.tampered_fields:
        return _deny("REQUEST_TAMPERING", "Request contains server-controlled fields: " + ", ".join(r.tampered_fields))
    if a in ("build.approve", "build.reject") and r.build_uploader_id == r.actor_id:
        return _deny("SELF_APPROVAL", "An uploader cannot approve or reject their own build")
    if a == "rollout.create" and r.build_uploader_id == r.actor_id:
        return _deny("SELF_RELEASE", "An uploader cannot release their own build")
    if a == "device.read" and r.resource_owner_id != r.actor_id:
        return _deny("OWNERSHIP_VIOLATION", "Device not found or not owned by caller")
    if a == "build.read" and r.actor_role == DEVELOPER and r.build_uploader_id not in (None, r.actor_id):
        return _deny("OWNERSHIP_VIOLATION", "Developers can only read their own builds")

    # ---- 2. role authorization --------------------------------------------
    if a not in ROLE_PERMISSIONS[r.actor_role]:
        return _deny("ROLE_NOT_PERMITTED", f"Role '{r.actor_role}' may not perform '{a}'")
    if r.actor_role in MFA_REQUIRED_ROLES and not r.actor_mfa_verified:
        return _deny("MFA_REQUIRED", "Multi-factor authentication is required for this role")

    # ---- 3. resource and approval checks ----------------------------------
    if a == "build.upload":
        if not r.signature_valid:
            return _deny("INVALID_SIGNATURE", "Build signature is missing or invalid")
        new, cur = parse_version(r.submitted_version), parse_version(r.current_version)
        if new is None:
            return _deny("INVALID_VERSION", "Version must be MAJOR.MINOR.PATCH")
        if cur is None:
            return _deny("INVALID_VERSION", "Current version is unavailable")
        if new <= cur:
            return _deny("VERSION_NOT_HIGHER", f"Version must be higher than {r.current_version}")

    elif a in ("build.approve", "build.reject", "rollout.create"):
        if r.build_status is None:
            return _deny("BUILD_NOT_FOUND", "Build not found", 404)
        if a == "build.approve" or a == "build.reject":
            if r.build_status != PENDING:
                return _deny("INVALID_BUILD_STATE", f"Build is {r.build_status}, not {PENDING}", 409)
            if a == "build.approve" and r.artifact_intact is not True:
                return _deny("ARTIFACT_TAMPERED", "Stored artifact no longer matches its recorded hash")
        else:
            if r.build_status != APPROVED:
                return _deny("BUILD_NOT_APPROVED", "Only approved builds can be rolled out")
            if r.artifact_intact is not True:
                return _deny("ARTIFACT_TAMPERED", "Stored artifact no longer matches its recorded hash")
            p = r.rollout_percentage
            if not isinstance(p, (int, float)) or isinstance(p, bool) or not math.isfinite(p) or p <= 0:
                return _deny("INVALID_PERCENTAGE", "Rollout percentage must be a positive number")
            if p > MAX_ROLLOUT_PERCENT:
                return _deny("ROLLOUT_LIMIT_EXCEEDED", f"Rollout may not exceed {MAX_ROLLOUT_PERCENT:g}%")

    elif a == "build.read":
        pass  # existence handled by the route (404) after authorization

    return _ALLOW
