
import math


ROLLING_UPDATE_CONFIG = {
    "enabled": True,

    # Number of instances updated at the same time
    "batch_size": 1,

    # Time to wait for replacement health
    "health_wait_timeout": 30,

    # Maximum time to wait for active requests
    "drain_timeout": 60,

    # Delay between batches
    "batch_delay": 2,

    # Restore old instance if replacement fails
    "rollback_on_failure": True,

    # Health check interval
    "health_check_interval": 2,
}


def validate_rolling_update_config(config=None):

    config = (
        ROLLING_UPDATE_CONFIG
        if config is None
        else config
    )

    if not isinstance(config, dict):
        raise ValueError(
            "Rolling update configuration must be a dictionary"
        )

    required = {
        "enabled",
        "batch_size",
        "health_wait_timeout",
        "drain_timeout",
        "batch_delay",
        "rollback_on_failure",
        "health_check_interval",
    }

    missing = required - set(config)

    if missing:
        raise ValueError(
            f"Missing rolling update settings: {sorted(missing)}"
        )

    if not isinstance(config["enabled"], bool):
        raise ValueError(
            "enabled must be boolean"
        )

    if not isinstance(config["rollback_on_failure"], bool):
        raise ValueError(
            "rollback_on_failure must be boolean"
        )

    def validate_number(name, minimum, maximum, integer=False):

        value = config[name]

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

    validate_number(
        "batch_size", 1, 100, integer=True
    )

    validate_number(
        "health_wait_timeout", 1, 3600
    )

    validate_number(
        "drain_timeout", 1, 3600
    )

    validate_number(
        "batch_delay", 0, 300
    )

    validate_number(
        "health_check_interval", 0.2, 60
    )

    return True


validate_rolling_update_config()
