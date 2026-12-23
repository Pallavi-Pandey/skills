from backend.policy_engine import MAX_ROLLOUT_PERCENT, PolicyRequest, evaluate, parse_version


def req(action, role="developer", actor_id=1, **kw):
    base = dict(actor_id=actor_id, actor_role=role, actor_active=True, actor_mfa_verified=(role == "approver"))
    base.update(kw)
    return PolicyRequest(action=action, **base)


def code(r):
    return evaluate(r).code


def test_parse_version_strict():
    assert parse_version("1.10.0") == (1, 10, 0)
    for bad in ("1.0", "01.0.0", "1.0.0-beta", " 1.0.0", "1.0.0\n", "a.b.c", None, 5):
        assert parse_version(bad) is None


def test_missing_identity_denied_401():
    d = evaluate(PolicyRequest(action="build.upload", identity_error="Missing bearer token"))
    assert (d.allowed, d.code, d.http_status) == (False, "NO_IDENTITY", 401)


def test_inactive_user_denied():
    assert code(req("build.upload", actor_active=False)) == "ACCOUNT_INACTIVE"


def test_token_role_tampering_denied():
    assert code(req("build.upload", token_tampered=True)) == "TOKEN_TAMPERING"


def test_valid_upload_allowed():
    r = req("build.upload", signature_valid=True, submitted_version="1.1.0", current_version="1.0.0")
    assert evaluate(r).allowed


def test_invalid_signature_denied():
    r = req("build.upload", signature_valid=False, submitted_version="1.1.0", current_version="1.0.0")
    assert code(r) == "INVALID_SIGNATURE"


def test_downgrade_and_same_version_denied():
    for v in ("0.9.0", "1.0.0"):
        r = req("build.upload", signature_valid=True, submitted_version=v, current_version="1.0.0")
        assert code(r) == "VERSION_NOT_HIGHER"


def test_numeric_not_lexical_version_compare():
    r = req("build.upload", signature_valid=True, submitted_version="1.10.0", current_version="1.9.0")
    assert evaluate(r).allowed


def test_metadata_tampering_denied():
    r = req("build.upload", signature_valid=True, submitted_version="1.1.0", current_version="1.0.0", tampered_fields=("status",))
    assert code(r) == "REQUEST_TAMPERING"


def test_self_approval_denied():
    r = req("build.approve", role="approver", actor_id=7, build_uploader_id=7, build_status="PENDING", artifact_intact=True)
    assert code(r) == "SELF_APPROVAL"


def test_developer_cannot_approve_other_build():
    r = req("build.approve", role="developer", actor_id=1, build_uploader_id=2, build_status="PENDING", artifact_intact=True)
    assert code(r) == "ROLE_NOT_PERMITTED"


def test_approver_without_mfa_denied():
    r = req("build.approve", role="approver", actor_mfa_verified=False, build_uploader_id=2, build_status="PENDING", artifact_intact=True)
    assert code(r) == "MFA_REQUIRED"


def test_valid_approval_allowed_and_not_repeatable():
    ok = req("build.approve", role="approver", actor_id=9, build_uploader_id=2, build_status="PENDING", artifact_intact=True)
    assert evaluate(ok).allowed
    again = req("build.approve", role="approver", actor_id=9, build_uploader_id=2, build_status="APPROVED", artifact_intact=True)
    assert code(again) == "INVALID_BUILD_STATE"


def test_tampered_artifact_cannot_be_approved():
    r = req("build.approve", role="approver", actor_id=9, build_uploader_id=2, build_status="PENDING", artifact_intact=False)
    assert code(r) == "ARTIFACT_TAMPERED"


def test_rollout_requires_approved_build():
    r = req("rollout.create", role="approver", actor_id=9, build_uploader_id=2, build_status="PENDING", artifact_intact=True, rollout_percentage=5)
    assert code(r) == "BUILD_NOT_APPROVED"


def test_rollout_limit():
    base = dict(role="approver", actor_id=9, build_uploader_id=2, build_status="APPROVED", artifact_intact=True)
    assert evaluate(req("rollout.create", rollout_percentage=MAX_ROLLOUT_PERCENT, **base)).allowed
    assert code(req("rollout.create", rollout_percentage=10.01, **base)) == "ROLLOUT_LIMIT_EXCEEDED"
    assert code(req("rollout.create", rollout_percentage=100, **base)) == "ROLLOUT_LIMIT_EXCEEDED"
    for bad in (0, -5, float("nan"), float("inf"), None, True):
        assert code(req("rollout.create", rollout_percentage=bad, **base)) == "INVALID_PERCENTAGE"


def test_self_release_denied():
    r = req("rollout.create", role="approver", actor_id=9, build_uploader_id=9, build_status="APPROVED", artifact_intact=True, rollout_percentage=5)
    assert code(r) == "SELF_RELEASE"


def test_device_ownership():
    assert evaluate(req("device.read", role="app_user", actor_id=3, resource_owner_id=3)).allowed
    assert code(req("device.read", role="app_user", actor_id=3, resource_owner_id=4)) == "OWNERSHIP_VIOLATION"
    assert code(req("device.read", role="app_user", actor_id=3, resource_owner_id=None)) == "OWNERSHIP_VIOLATION"


def test_auditor_read_only():
    assert evaluate(req("audit.read", role="auditor")).allowed
    assert code(req("audit.modify", role="auditor")) == "AUDIT_IMMUTABLE"
    assert code(req("audit.read", role="developer")) == "ROLE_NOT_PERMITTED"


def test_unknown_action_default_deny():
    assert code(req("system.shutdown")) == "UNKNOWN_ACTION"


def test_developer_reads_only_own_builds():
    assert evaluate(req("build.read", actor_id=1, build_uploader_id=1)).allowed
    assert code(req("build.read", actor_id=1, build_uploader_id=2)) == "OWNERSHIP_VIOLATION"
