
import math
import re

from datetime import datetime, timezone


class BudgetManager:

    def __init__(
        self,
        monthly_budget=100,
        warning_threshold=80,
        currency="USD",
    ):

        self.monthly_budget = self._validate_amount(
            monthly_budget,
            "monthly_budget",
        )

        if self.monthly_budget <= 0:
            raise ValueError(
                "Monthly budget must be greater than zero"
            )

        self.warning_threshold = self._validate_threshold(
            warning_threshold
        )

        self.currency = self._validate_currency(currency)

        self.spending = 0.0

        self.alerts = []
        self.history = []

        self.last_alert_level = "normal"

        self.max_history = 500
        self.max_alerts = 100

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_amount(amount, field_name="amount"):

        if isinstance(amount, bool):
            raise ValueError(
                f"{field_name} must be numeric"
            )

        try:
            value = float(amount)

        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                f"{field_name} must be a valid number"
            )

        if not math.isfinite(value) or value < 0:
            raise ValueError(
                f"{field_name} must be finite and non-negative"
            )

        return value

    @staticmethod
    def _validate_threshold(threshold):

        if isinstance(threshold, bool):
            raise ValueError(
                "Warning threshold must be numeric"
            )

        try:
            threshold = float(threshold)

        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "Warning threshold must be numeric"
            )

        if (
            not math.isfinite(threshold)
            or not 0 < threshold <= 100
        ):
            raise ValueError(
                "Warning threshold must be between 0 and 100"
            )

        return threshold

    @staticmethod
    def _validate_currency(currency):

        if not isinstance(currency, str):
            raise ValueError(
                "Currency must be a string"
            )

        currency = currency.strip().upper()

        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError(
                "Currency must be a three-letter ISO-style code"
            )

        return currency

    @staticmethod
    def _timestamp():

        return datetime.now(
            timezone.utc
        ).isoformat()

    @staticmethod
    def _validate_limit(limit, default, maximum):

        if isinstance(limit, bool):
            return default

        try:
            limit = int(limit)

        except (TypeError, ValueError, OverflowError):
            return default

        return max(
            1,
            min(limit, maximum),
        )

    # =====================================
    # CALCULATE USAGE
    # =====================================

    def _calculate_usage(self):

        usage = (
            self.spending / self.monthly_budget
        ) * 100

        if not math.isfinite(usage):
            return float("inf")

        return usage

    # =====================================
    # DETERMINE BUDGET LEVEL
    # =====================================

    def _get_budget_level(self):

        usage = self._calculate_usage()

        if usage >= 100:
            return "critical"

        if usage >= self.warning_threshold:
            return "warning"

        return "normal"

    # =====================================
    # UPDATE SPENDING
    # =====================================

    def update_spending(self, amount):

        amount = self._validate_amount(amount)

        self.spending = amount

        return self._evaluate_budget()

    # =====================================
    # ADD SPENDING
    # =====================================

    def add_spending(self, amount):

        amount = self._validate_amount(amount)

        new_spending = self.spending + amount

        if not math.isfinite(new_spending):
            raise ValueError(
                "Total spending exceeds supported numeric range"
            )

        self.spending = new_spending

        return self._evaluate_budget()

    # =====================================
    # BUDGET EVALUATION
    # =====================================

    def _evaluate_budget(self):

        usage = self._calculate_usage()

        level = self._get_budget_level()

        messages = {
            "normal": "Spending is within budget",
            "warning": "Budget is approaching its limit",
            "critical": "Budget limit exceeded",
        }

        remaining = max(
            0.0,
            self.monthly_budget - self.spending,
        )

        result = {
            "level": level,
            "message": messages[level],
            "spending": round(self.spending, 4),
            "budget": round(self.monthly_budget, 4),
            "usage_percent": (
                round(usage, 2)
                if math.isfinite(usage)
                else None
            ),
            "remaining_budget": round(
                remaining,
                4,
            ),
            "currency": self.currency,
            "timestamp": self._timestamp(),
        }

        self.history.append(result.copy())

        self.history = self.history[
            -self.max_history:
        ]

        # Record only transitions into warning or critical.
        if (
            level != "normal"
            and level != self.last_alert_level
        ):

            self.alerts.append(result.copy())

            self.alerts = self.alerts[
                -self.max_alerts:
            ]

        self.last_alert_level = level

        return result.copy()

    # =====================================
    # UPDATE BUDGET
    # =====================================

    def set_budget(self, amount):

        amount = self._validate_amount(
            amount,
            "monthly_budget",
        )

        if amount <= 0:
            raise ValueError(
                "Monthly budget must be greater than zero"
            )

        self.monthly_budget = amount

        return self._evaluate_budget()

    # =====================================
    # UPDATE WARNING THRESHOLD
    # =====================================

    def set_warning_threshold(self, threshold):

        self.warning_threshold = self._validate_threshold(
            threshold
        )

        return self._evaluate_budget()

    # =====================================
    # UPDATE CURRENCY
    # =====================================

    def set_currency(self, currency):

        self.currency = self._validate_currency(
            currency
        )

        return self._evaluate_budget()

    # =====================================
    # GET STATUS
    # =====================================

    def get_status(self):

        usage = self._calculate_usage()

        remaining = max(
            0.0,
            self.monthly_budget - self.spending,
        )

        return {
            "status": self._get_budget_level(),
            "monthly_budget": round(
                self.monthly_budget,
                4,
            ),
            "current_spending": round(
                self.spending,
                4,
            ),
            "remaining_budget": round(
                remaining,
                4,
            ),
            "usage_percent": (
                round(usage, 2)
                if math.isfinite(usage)
                else None
            ),
            "warning_threshold": self.warning_threshold,
            "currency": self.currency,
            "alerts": [
                alert.copy()
                for alert in self.alerts[-20:]
            ],
        }

    # =====================================
    # GET HISTORY
    # =====================================

    def get_history(self, limit=50):

        limit = self._validate_limit(
            limit,
            default=50,
            maximum=self.max_history,
        )

        return {
            "total_records": len(self.history),
            "records": [
                record.copy()
                for record in self.history[-limit:]
            ],
        }

    # =====================================
    # GET ALERTS
    # =====================================

    def get_alerts(self, limit=50):

        limit = self._validate_limit(
            limit,
            default=50,
            maximum=self.max_alerts,
        )

        return [
            alert.copy()
            for alert in self.alerts[-limit:]
        ]

    # =====================================
    # RESET
    # =====================================

    def reset(self):

        self.spending = 0.0

        self.alerts.clear()
        self.history.clear()

        self.last_alert_level = "normal"

        return {
            "status": "success",
            "message": "Budget tracking reset",
            "spending": 0.0,
            "currency": self.currency,
            "timestamp": self._timestamp(),
        }
