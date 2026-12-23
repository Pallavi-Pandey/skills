from typing import Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from .config import settings

_MAX_B64 = (settings.max_artifact_bytes // 3 + 1) * 4 + 8


class Body(BaseModel):
    """Extra fields are accepted on purpose so the policy engine can detect and audit tampering attempts."""

    model_config = ConfigDict(extra="allow")

    def unexpected_fields(self) -> Tuple[str, ...]:
        return tuple(sorted((self.model_extra or {}).keys()))


class LoginRequest(Body):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    otp: Optional[str] = Field(default=None, max_length=16)


class MfaEnrollRequest(Body):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class MfaConfirmRequest(MfaEnrollRequest):
    otp: str = Field(min_length=1, max_length=16)


class BuildUpload(Body):
    version: str = Field(max_length=32)
    artifact_b64: str = Field(max_length=_MAX_B64)
    signature: str = Field(max_length=256)


class DecisionBody(Body):
    reason: Optional[str] = Field(default=None, max_length=500)


class RolloutCreate(Body):
    build_id: int
    percentage: float


class DeviceCreate(Body):
    name: str = Field(min_length=1, max_length=100)
