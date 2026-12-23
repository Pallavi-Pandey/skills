
import math
from urllib.parse import urlparse


LOAD_TEST_CONFIG = {

    "enabled": True,

    # Load balancer endpoint
    "target_url": "http://127.0.0.1:8080/work",

    # Workload duration sent to each backend request
    "default_duration": 0.2,

    # Default load pattern
    "default_pattern": "steady",

    # Default concurrent workers
    "default_concurrency": 10,

    # Maximum concurrent workers
    "max_concurrency": 500,

    # Default test duration
    "default_test_duration": 30,

    # Maximum test duration
    "max_test_duration": 3600,

    # HTTP request timeout
    "request_timeout": 10,

    # Worker ramp interval
    "ramp_interval": 0.5,

    # Supported load patterns
    "patterns": {
        "steady": {
            "description": "Maintain constant request concurrency"
        },
        "ramp": {
            "description": "Gradually increase request concurrency"
        },
        "spike": {
            "description": "Suddenly increase request concurrency"
        },
    },
}


# =====================================
# NUMERIC VALIDATION HELPERS
# =====================================

def _validate_number(
    name,
    value,
    minimum,
    maximum,
    integer=False,
):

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
            f"{name} must be between {minimum} and {maximum}"
        )


# =====================================
# CONFIGURATION VALIDATION
# =====================================

def validate_load_test_config(config=None):

    settings = (
        LOAD_TEST_CONFIG
        if config is None
        else config
    )

    if not isinstance(settings, dict):
        raise ValueError(
            "Load testing configuration must be a dictionary"
        )

    required = {
        "enabled",
        "target_url",
        "default_duration",
        "default_pattern",
        "default_concurrency",
        "max_concurrency",
        "default_test_duration",
        "max_test_duration",
        "request_timeout",
        "ramp_interval",
        "patterns",
    }

    missing = required - set(settings)

    if missing:
        raise ValueError(
            f"Missing load testing configuration: {sorted(missing)}"
        )

    # =====================================
    # BOOLEAN VALIDATION
    # =====================================

    if not isinstance(settings["enabled"], bool):
        raise ValueError(
            "enabled must be boolean"
        )

    # =====================================
    # URL VALIDATION
    # =====================================

    target_url = settings["target_url"]

    if not isinstance(target_url, str):
        raise ValueError(
            "target_url must be a string"
        )

    parsed = urlparse(target_url)

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
    ):
        raise ValueError(
            "target_url must be a valid HTTP or HTTPS URL"
        )

    try:
        parsed.port
    except ValueError as exc:
        raise ValueError(
            "target_url contains an invalid port"
        ) from exc

    # =====================================
    # NUMERIC VALIDATION
    # =====================================

    _validate_number(
        "default_duration",
        settings["default_duration"],
        0,
        300,
    )

    _validate_number(
        "default_concurrency",
        settings["default_concurrency"],
        1,
        10000,
        integer=True,
    )

    _validate_number(
        "max_concurrency",
        settings["max_concurrency"],
        1,
        10000,
        integer=True,
    )

    _validate_number(
        "default_test_duration",
        settings["default_test_duration"],
        1,
        86400,
        integer=True,
    )

    _validate_number(
        "max_test_duration",
        settings["max_test_duration"],
        1,
        86400,
        integer=True,
    )

    _validate_number(
        "request_timeout",
        settings["request_timeout"],
        0.1,
        300,
    )

    _validate_number(
        "ramp_interval",
        settings["ramp_interval"],
        0.05,
        60,
    )

    # =====================================
    # CROSS-FIELD VALIDATION
    # =====================================

    if (
        settings["max_concurrency"]
        < settings["default_concurrency"]
    ):
        raise ValueError(
            "max_concurrency cannot be lower than default_concurrency"
        )

    if (
        settings["max_test_duration"]
        < settings["default_test_duration"]
    ):
        raise ValueError(
            "max_test_duration cannot be lower than default_test_duration"
        )

    # =====================================
    # PATTERN VALIDATION
    # =====================================

    patterns = settings["patterns"]

    if not isinstance(patterns, dict):
        raise ValueError(
            "patterns must be a dictionary"
        )

    supported = {
        "steady",
        "ramp",
        "spike",
    }

    if not supported.issubset(patterns):
        raise ValueError(
            "Missing supported load patterns"
        )

    for name in supported:

        if not isinstance(patterns[name], dict):
            raise ValueError(
                f"Pattern configuration must be a dictionary: {name}"
            )

        description = patterns[name].get("description")

        if not isinstance(description, str) or not description.strip():
            raise ValueError(
                f"Invalid pattern description: {name}"
            )

    default_pattern = settings["default_pattern"]

    if (
        not isinstance(default_pattern, str)
        or default_pattern not in supported
    ):
        raise ValueError(
            "default_pattern must be steady, ramp, or spike"
        )

    return True


# =====================================
# INITIAL VALIDATION
# =====================================

validate_load_test_config()
