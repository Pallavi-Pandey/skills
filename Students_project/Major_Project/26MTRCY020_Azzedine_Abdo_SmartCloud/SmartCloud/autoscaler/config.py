
import math
import re


CONFIG = {

    # =====================================
    # INSTANCE LIMITS
    # =====================================

    "min_instances": 2,
    "max_instances": 5,

    # =====================================
    # CPU SCALING THRESHOLDS
    # =====================================

    "scale_out_threshold": 70,
    "scale_in_threshold": 30,

    # =====================================
    # SCALING TIMING
    # =====================================

    "evaluation_period": 10,
    "cooldown": 30,
    "monitor_interval": 2,
    "cpu_sample_interval": 2,

    # =====================================
    # CLOUD BURSTING
    # =====================================

    "cloud_bursting_enabled": True,

    "public_pool_max_instances": 3,
    "public_instance_cost": 0.05,

    "private_instance_cost": 0.02,

    "currency": "USD",

    # =====================================
    # MONITORING
    # =====================================

    "enable_cpu_monitoring": True,
    "enable_scaling": True,

}


def _validate_number(
    name,
    value,
    minimum=None,
    maximum=None,
    integer=False,
):

    if isinstance(value, bool) or not isinstance(
        value,
        (int, float),
    ):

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

    if minimum is not None and value < minimum:

        raise ValueError(
            f"{name} must be at least {minimum}"
        )

    if maximum is not None and value > maximum:

        raise ValueError(
            f"{name} must not exceed {maximum}"
        )

    return value


def validate_config(config=None):

    settings = CONFIG if config is None else config

    if not isinstance(settings, dict):

        raise ValueError(
            "Configuration must be a dictionary"
        )

    required = {

        "min_instances",
        "max_instances",

        "scale_in_threshold",
        "scale_out_threshold",

        "evaluation_period",
        "cooldown",
        "monitor_interval",
        "cpu_sample_interval",

        "cloud_bursting_enabled",
        "public_pool_max_instances",

        "public_instance_cost",
        "private_instance_cost",

        "currency",

        "enable_cpu_monitoring",
        "enable_scaling",

    }

    missing = required - set(settings)

    if missing:

        raise ValueError(
            f"Missing configuration keys: {sorted(missing)}"
        )

    # =====================================
    # INSTANCE LIMITS
    # =====================================

    minimum = _validate_number(
        "min_instances",
        settings["min_instances"],
        minimum=1,
        maximum=1000,
        integer=True,
    )

    maximum = _validate_number(
        "max_instances",
        settings["max_instances"],
        minimum=1,
        maximum=1000,
        integer=True,
    )

    if maximum < minimum:

        raise ValueError(
            "max_instances cannot be lower than min_instances"
        )

    # =====================================
    # CPU THRESHOLDS
    # =====================================

    scale_in = _validate_number(
        "scale_in_threshold",
        settings["scale_in_threshold"],
        minimum=0,
        maximum=100,
    )

    scale_out = _validate_number(
        "scale_out_threshold",
        settings["scale_out_threshold"],
        minimum=0,
        maximum=100,
    )

    if scale_in >= scale_out:

        raise ValueError(
            "scale_in_threshold must be lower than scale_out_threshold"
        )

    # =====================================
    # TIMING
    # =====================================

    _validate_number(
        "evaluation_period",
        settings["evaluation_period"],
        minimum=0.1,
        maximum=3600,
    )

    _validate_number(
        "cooldown",
        settings["cooldown"],
        minimum=0,
        maximum=86400,
    )

    _validate_number(
        "monitor_interval",
        settings["monitor_interval"],
        minimum=0.1,
        maximum=300,
    )

    _validate_number(
        "cpu_sample_interval",
        settings["cpu_sample_interval"],
        minimum=0.1,
        maximum=300,
    )

    # =====================================
    # CLOUD BURSTING
    # =====================================

    public_max = _validate_number(
        "public_pool_max_instances",
        settings["public_pool_max_instances"],
        minimum=0,
        maximum=1000,
        integer=True,
    )

    boolean_keys = (
        "cloud_bursting_enabled",
        "enable_cpu_monitoring",
        "enable_scaling",
    )

    for key in boolean_keys:

        if not isinstance(settings[key], bool):

            raise ValueError(
                f"{key} must be boolean"
            )

    if (
        settings["cloud_bursting_enabled"]
        and public_max < 1
    ):

        raise ValueError(
            "Public pool must allow at least one instance when cloud bursting is enabled"
        )

    # =====================================
    # INSTANCE COSTS
    # =====================================

    _validate_number(
        "public_instance_cost",
        settings["public_instance_cost"],
        minimum=0,
        maximum=1000000,
    )

    _validate_number(
        "private_instance_cost",
        settings["private_instance_cost"],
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
            currency.strip(),
        )
    ):

        raise ValueError(
            "currency must be a three-letter uppercase code"
        )

    return True


validate_config()
