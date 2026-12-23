
import math


class SettingsValidator:

    POLICIES = {
        "round_robin",
        "least_connections",
        "weighted",
    }

    BOOLEAN_KEYS = {
        "enabled",
        "debug",
        "auto_recovery",
        "rollback_on_failure",
        "enable_cpu_monitoring",
        "enable_scaling",
    }

    INTEGER_KEYS = {
        "min_instances",
        "max_instances",
        "private_max_instances",
        "public_max_instances",
        "batch_size",
        "evaluation_period",
        "cooldown",
        "monitor_interval",
        "cpu_sample_interval",
        "check_interval",
        "request_timeout",
        "failure_threshold",
        "recovery_threshold",
        "max_concurrent_checks",
        "history_limit",
        "health_wait_timeout",
        "drain_timeout",
        "health_check_interval",
        "batch_delay",
        "public_port_start",
        "instance_weight",
        "instance_startup_retries",
        "max_concurrency",
        "default_concurrency",
        "default_test_duration",
        "max_test_duration",
    }

    @staticmethod
    def _number(
        value,
        name,
        errors,
        minimum=None,
        maximum=None,
        integer=False,
    ):

        if isinstance(value, bool):
            errors.append(f"{name} must be a valid number")
            return None

        try:
            number = float(value)

            if not math.isfinite(number):
                raise ValueError

        except (TypeError, ValueError, OverflowError):

            errors.append(f"{name} must be a valid number")
            return None

        if integer and not number.is_integer():
            errors.append(f"{name} must be an integer")

        if minimum is not None and number < minimum:
            errors.append(
                f"{name} must be at least {minimum}"
            )

        if maximum is not None and number > maximum:
            errors.append(
                f"{name} cannot exceed {maximum}"
            )

        return number

    @staticmethod
    def _section(settings, name, errors):

        value = settings.get(name, {})

        if not isinstance(value, dict):
            errors.append(
                f"{name} settings must be an object"
            )
            return {}

        return value

    @staticmethod
    def _validate_booleans(sections, errors):

        for section_name, section in sections.items():

            for key, value in section.items():

                if (
                    key in SettingsValidator.BOOLEAN_KEYS
                    and not isinstance(value, bool)
                ):
                    errors.append(
                        f"{section_name}.{key} must be a boolean"
                    )

    @staticmethod
    def _validate_integer_fields(sections, errors):

        for section_name, section in sections.items():

            for key, value in section.items():

                if key in SettingsValidator.INTEGER_KEYS:

                    SettingsValidator._number(
                        value,
                        f"{section_name}.{key}",
                        errors,
                        minimum=0,
                        integer=True,
                    )

    @staticmethod
    def validate(settings):

        errors = []

        if not isinstance(settings, dict):
            return {
                "valid": False,
                "errors": ["Settings must be an object"],
            }

        # =====================================
        # SECTIONS
        # =====================================

        section_names = (
            "application",
            "load_balancer",
            "autoscaling",
            "cloud_bursting",
            "health_monitoring",
            "rolling_updates",
            "load_testing",
            "cost_management",
        )

        sections = {
            name: SettingsValidator._section(
                settings,
                name,
                errors,
            )
            for name in section_names
        }

        if errors:
            return {
                "valid": False,
                "errors": errors,
            }

        application = sections["application"]
        load_balancer = sections["load_balancer"]
        autoscaling = sections["autoscaling"]
        bursting = sections["cloud_bursting"]
        health = sections["health_monitoring"]
        rolling = sections["rolling_updates"]
        testing = sections["load_testing"]
        costs = sections["cost_management"]

        SettingsValidator._validate_booleans(
            sections,
            errors,
        )

        SettingsValidator._validate_integer_fields(
            sections,
            errors,
        )

        # =====================================
        # APPLICATION
        # =====================================

        for key in ("name", "version", "environment"):

            if key in application:

                if (
                    not isinstance(application[key], str)
                    or not application[key].strip()
                ):
                    errors.append(
                        f"application.{key} must be a non-empty string"
                    )

        # =====================================
        # LOAD BALANCER
        # =====================================

        policy = load_balancer.get(
            "default_policy",
            "round_robin",
        )

        if (
            not isinstance(policy, str)
            or policy not in SettingsValidator.POLICIES
        ):
            errors.append(
                "Invalid load balancer policy"
            )

        if "port" in load_balancer:

            SettingsValidator._number(
                load_balancer["port"],
                "load_balancer.port",
                errors,
                minimum=1,
                maximum=65535,
                integer=True,
            )

        if "host" in load_balancer:

            host = load_balancer["host"]

            if (
                not isinstance(host, str)
                or not host.strip()
            ):
                errors.append(
                    "load_balancer.host must be a non-empty string"
                )

        # =====================================
        # AUTO SCALING
        # =====================================

        minimum = SettingsValidator._number(
            autoscaling.get("min_instances", 1),
            "autoscaling.min_instances",
            errors,
            minimum=1,
            integer=True,
        )

        maximum = SettingsValidator._number(
            autoscaling.get("max_instances", 1),
            "autoscaling.max_instances",
            errors,
            minimum=1,
            integer=True,
        )

        if (
            minimum is not None
            and maximum is not None
            and maximum < minimum
        ):
            errors.append(
                "Maximum instances cannot be below minimum"
            )

        scale_out = SettingsValidator._number(
            autoscaling.get("scale_out_threshold", 70),
            "autoscaling.scale_out_threshold",
            errors,
            minimum=0,
            maximum=100,
        )

        scale_in = SettingsValidator._number(
            autoscaling.get("scale_in_threshold", 30),
            "autoscaling.scale_in_threshold",
            errors,
            minimum=0,
            maximum=100,
        )

        if (
            scale_in is not None
            and scale_out is not None
            and scale_in >= scale_out
        ):
            errors.append(
                "Scale in threshold must be below scale out threshold"
            )

        for key in (
            "evaluation_period",
            "cooldown",
            "monitor_interval",
            "cpu_sample_interval",
        ):

            if key in autoscaling:

                SettingsValidator._number(
                    autoscaling[key],
                    f"autoscaling.{key}",
                    errors,
                    minimum=1,
                    integer=True,
                )

        # =====================================
        # CLOUD BURSTING
        # =====================================

        private_max = SettingsValidator._number(
            bursting.get(
                "private_max_instances",
                maximum if maximum is not None else 1,
            ),
            "cloud_bursting.private_max_instances",
            errors,
            minimum=1,
            integer=True,
        )

        SettingsValidator._number(
            bursting.get("public_max_instances", 0),
            "cloud_bursting.public_max_instances",
            errors,
            minimum=0,
            integer=True,
        )

        if (
            maximum is not None
            and private_max is not None
            and maximum != private_max
        ):
            errors.append(
                "Autoscaling maximum must match private pool maximum"
            )

        for key in (
            "private_instance_cost",
            "public_instance_cost",
        ):

            if key in bursting:

                SettingsValidator._number(
                    bursting[key],
                    f"cloud_bursting.{key}",
                    errors,
                    minimum=0,
                )

        if "public_port_start" in bursting:

            SettingsValidator._number(
                bursting["public_port_start"],
                "cloud_bursting.public_port_start",
                errors,
                minimum=1,
                maximum=65535,
                integer=True,
            )

        # =====================================
        # HEALTH MONITORING
        # =====================================

        for key in (
            "check_interval",
            "request_timeout",
            "failure_threshold",
            "recovery_threshold",
            "max_concurrent_checks",
            "history_limit",
        ):

            if key in health:

                SettingsValidator._number(
                    health[key],
                    f"health_monitoring.{key}",
                    errors,
                    minimum=1,
                    integer=True,
                )

        if "health_endpoint" in health:

            endpoint = health["health_endpoint"]

            if (
                not isinstance(endpoint, str)
                or not endpoint.startswith("/")
                or endpoint.startswith("//")
                or ".." in endpoint.split("/")
                or "\\" in endpoint
                or "?" in endpoint
                or "#" in endpoint
            ):
                errors.append(
                    "health_monitoring.health_endpoint must be a safe absolute path"
                )

        # =====================================
        # ROLLING UPDATES
        # =====================================

        for key in (
            "batch_size",
            "health_wait_timeout",
            "drain_timeout",
            "health_check_interval",
        ):

            if key in rolling:

                SettingsValidator._number(
                    rolling[key],
                    f"rolling_updates.{key}",
                    errors,
                    minimum=1,
                    integer=True,
                )

        if "batch_delay" in rolling:

            SettingsValidator._number(
                rolling["batch_delay"],
                "rolling_updates.batch_delay",
                errors,
                minimum=0,
            )

        # =====================================
        # LOAD TESTING
        # =====================================

        for key in (
            "max_concurrency",
            "default_concurrency",
            "default_test_duration",
            "max_test_duration",
        ):

            if key in testing:

                SettingsValidator._number(
                    testing[key],
                    f"load_testing.{key}",
                    errors,
                    minimum=1,
                    integer=key in {
                        "max_concurrency",
                        "default_concurrency",
                        "max_test_duration",
                        "default_test_duration",
                    },
                )

        if (
            "default_concurrency" in testing
            and "max_concurrency" in testing
        ):

            default_concurrency = testing["default_concurrency"]
            max_concurrency = testing["max_concurrency"]

            if (
                isinstance(default_concurrency, (int, float))
                and isinstance(max_concurrency, (int, float))
                and default_concurrency > max_concurrency
            ):
                errors.append(
                    "Default concurrency cannot exceed maximum concurrency"
                )

        if (
            "default_test_duration" in testing
            and "max_test_duration" in testing
        ):

            default_duration = testing["default_test_duration"]
            max_duration = testing["max_test_duration"]

            if (
                isinstance(default_duration, (int, float))
                and isinstance(max_duration, (int, float))
                and default_duration > max_duration
            ):
                errors.append(
                    "Default test duration cannot exceed maximum test duration"
                )

        # =====================================
        # COST MANAGEMENT
        # =====================================

        SettingsValidator._number(
            costs.get("monthly_budget", 100),
            "cost_management.monthly_budget",
            errors,
            minimum=0,
        )

        SettingsValidator._number(
            costs.get("warning_threshold", 80),
            "cost_management.warning_threshold",
            errors,
            minimum=0,
            maximum=100,
        )

        # =====================================
        # CURRENCY
        # =====================================

        for section_name, section in (
            ("cloud_bursting", bursting),
            ("cost_management", costs),
        ):

            if "currency" in section:

                currency = section["currency"]

                if (
                    not isinstance(currency, str)
                    or len(currency.strip()) != 3
                    or not currency.isalpha()
                ):
                    errors.append(
                        f"{section_name}.currency must be a 3-letter currency code"
                    )

        return {
            "valid": len(errors) == 0,
            "errors": errors,
        }
