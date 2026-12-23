
import math
import re


BURST_CONFIG = {

    # =====================================
    # CLOUD BURSTING
    # =====================================

    "enabled": True,

    # =====================================
    # INSTANCE LIMITS
    # =====================================

    "private_max_instances": 5,
    "public_max_instances": 3,

    # =====================================
    # INSTANCE COST
    # =====================================

    "private_instance_cost": 0.02,
    "public_instance_cost": 0.05,

    "currency": "USD",

    # =====================================
    # NETWORK CONFIGURATION
    # =====================================

    "public_port_start": 8100,

    # =====================================
    # INSTANCE CONFIGURATION
    # =====================================

    "instance_weight": 1,

    "instance_health_timeout": 30,

    "instance_startup_retries": 20,

    "instance_startup_interval": 1,

}


# =====================================
# NUMBER VALIDATION
# =====================================

def _validate_number(
    name,
    value,
    minimum=None,
    maximum=None,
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

    if minimum is not None and value < minimum:
        raise ValueError(
            f"{name} must be at least {minimum}"
        )

    if maximum is not None and value > maximum:
        raise ValueError(
            f"{name} must not exceed {maximum}"
        )

    if integer and int(value) != value:
        raise ValueError(
            f"{name} must be an integer"
        )

    return int(value) if integer else float(value)


# =====================================
# CONFIGURATION VALIDATION
# =====================================

def validate_burst_config(config=None):

    settings = (
        config
        if config is not None
        else BURST_CONFIG
    )

    if not isinstance(settings, dict):
        raise ValueError(
            "Burst configuration must be a dictionary"
        )

    required = {
        "enabled",
        "private_max_instances",
        "public_max_instances",
        "private_instance_cost",
        "public_instance_cost",
        "currency",
        "public_port_start",
        "instance_weight",
        "instance_health_timeout",
        "instance_startup_retries",
        "instance_startup_interval",
    }

    missing = required.difference(settings)

    if missing:
        raise ValueError(
            "Missing burst configuration keys: "
            + ", ".join(sorted(missing))
        )

    # =====================================
    # ENABLED
    # =====================================

    if not isinstance(settings["enabled"], bool):
        raise ValueError(
            "enabled must be boolean"
        )

    # =====================================
    # INSTANCE LIMITS
    # =====================================

    private_max = _validate_number(
        "private_max_instances",
        settings["private_max_instances"],
        minimum=1,
        maximum=1000,
        integer=True,
    )

    public_max = _validate_number(
        "public_max_instances",
        settings["public_max_instances"],
        minimum=0,
        maximum=1000,
        integer=True,
    )

    if settings["enabled"] and public_max < 1:
        raise ValueError(
            "Public instances must be allowed when bursting is enabled"
        )

    # =====================================
    # INSTANCE COST
    # =====================================

    _validate_number(
        "private_instance_cost",
        settings["private_instance_cost"],
        minimum=0,
        maximum=1000000,
    )

    _validate_number(
        "public_instance_cost",
        settings["public_instance_cost"],
        minimum=0,
        maximum=1000000,
    )

    # =====================================
    # CURRENCY
    # =====================================

    currency = settings["currency"]

    if (
        not isinstance(currency, str)
        or not re.fullmatch(
            r"[A-Z]{3}",
            currency,
        )
    ):
        raise ValueError(
            "currency must be a three-letter uppercase ISO code"
        )

    # =====================================
    # NETWORK CONFIGURATION
    # =====================================

    port_start = _validate_number(
        "public_port_start",
        settings["public_port_start"],
        minimum=1,
        maximum=65535,
        integer=True,
    )

    if public_max > 0:

        last_port = port_start + public_max - 1

        if last_port > 65535:
            raise ValueError(
                "Public instance port range exceeds 65535"
            )

    # =====================================
    # INSTANCE WEIGHT
    # =====================================

    _validate_number(
        "instance_weight",
        settings["instance_weight"],
        minimum=1,
        maximum=10000,
        integer=True,
    )

    # =====================================
    # HEALTH TIMEOUT
    # =====================================

    _validate_number(
        "instance_health_timeout",
        settings["instance_health_timeout"],
        minimum=0.1,
        maximum=3600,
    )

    # =====================================
    # STARTUP RETRIES
    # =====================================

    _validate_number(
        "instance_startup_retries",
        settings["instance_startup_retries"],
        minimum=1,
        maximum=1000,
        integer=True,
    )

    # =====================================
    # STARTUP INTERVAL
    # =====================================

    _validate_number(
        "instance_startup_interval",
        settings["instance_startup_interval"],
        minimum=0.1,
        maximum=300,
    )

    return True


# =====================================
# INITIAL VALIDATION
# =====================================

validate_burst_config()
