
import math
from urllib.parse import urlsplit


HEALTH_CONFIG = {
    "check_interval": 5,
    "request_timeout": 3,
    "failure_threshold": 2,
    "recovery_threshold": 2,
    "health_endpoint": "/health",
    "max_concurrent_checks": 100,
    "auto_recovery": True,
    "enabled": True,
    "history_limit": 100,
}


def validate_health_config(config=None):

    settings = HEALTH_CONFIG if config is None else config

    if not isinstance(settings, dict):
        raise ValueError(
            "Health configuration must be a dictionary"
        )

    required = {
        "check_interval",
        "request_timeout",
        "failure_threshold",
        "recovery_threshold",
        "health_endpoint",
        "max_concurrent_checks",
        "auto_recovery",
        "enabled",
        "history_limit",
    }

    missing = required - set(settings)

    if missing:
        raise ValueError(
            f"Missing health configuration: {sorted(missing)}"
        )

    # =====================================
    # BOOLEAN VALIDATION
    # =====================================

    for key in ("enabled", "auto_recovery"):

        if not isinstance(settings[key], bool):
            raise ValueError(
                f"{key} must be boolean"
            )

    # =====================================
    # NUMERIC VALIDATION
    # =====================================

    def validate_number(
        name,
        minimum,
        maximum,
        integer=False,
    ):

        value = settings[name]

        if isinstance(value, bool):
            raise ValueError(
                f"{name} must be numeric"
            )

        if not isinstance(value, (int, float)):
            raise ValueError(
                f"{name} must be numeric"
            )

        if not math.isfinite(value):
            raise ValueError(
                f"{name} must be finite"
            )

        if integer and not isinstance(value, int):
            raise ValueError(
                f"{name} must be an integer"
            )

        if not minimum <= value <= maximum:
            raise ValueError(
                f"{name} must be between "
                f"{minimum} and {maximum}"
            )

    validate_number(
        "check_interval",
        0.2,
        3600,
    )

    validate_number(
        "request_timeout",
        0.1,
        300,
    )

    validate_number(
        "failure_threshold",
        1,
        100,
        integer=True,
    )

    validate_number(
        "recovery_threshold",
        1,
        100,
        integer=True,
    )

    validate_number(
        "max_concurrent_checks",
        1,
        10000,
        integer=True,
    )

    validate_number(
        "history_limit",
        1,
        100000,
        integer=True,
    )

    # =====================================
    # ENDPOINT VALIDATION
    # =====================================

    endpoint = settings["health_endpoint"]

    if not isinstance(endpoint, str):
        raise ValueError(
            "health_endpoint must be a string"
        )

    if (
        not endpoint
        or not endpoint.startswith("/")
        or endpoint.startswith("//")
        or "\\" in endpoint
        or "?" in endpoint
        or "#" in endpoint
        or any(ord(char) < 32 for char in endpoint)
    ):
        raise ValueError(
            "health_endpoint must be a valid absolute path"
        )

    parsed = urlsplit(endpoint)

    if (
        parsed.scheme
        or parsed.netloc
        or parsed.query
        or parsed.fragment
        or parsed.path != endpoint
        or ".." in parsed.path.split("/")
    ):
        raise ValueError(
            "health_endpoint contains an invalid path"
        )

    return True


validate_health_config()
