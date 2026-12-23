
import copy
import logging
import math
import threading
import uuid

from collections import deque
from datetime import datetime, timezone


logger = logging.getLogger("SmartCloud.AlertManager")


class AlertManager:

    def __init__(
        self,
        cpu_threshold=85,
        memory_threshold=90,
        latency_threshold=1000,
        error_rate_threshold=10,
        history_limit=500,
    ):

        self.thresholds = {
            "cpu_percent": self._validate_threshold(
                cpu_threshold,
                "cpu_percent",
                maximum=100,
            ),
            "memory_percent": self._validate_threshold(
                memory_threshold,
                "memory_percent",
                maximum=100,
            ),
            "latency_ms": self._validate_threshold(
                latency_threshold,
                "latency_ms",
            ),
            "error_rate": self._validate_threshold(
                error_rate_threshold,
                "error_rate",
                maximum=100,
            ),
        }

        self.history_limit = self._validate_integer(
            history_limit,
            "history_limit",
            minimum=1,
        )

        self.alerts = deque(
            maxlen=self.history_limit
        )

        self.active_alerts = {}

        self.total_evaluations = 0
        self.total_alerts_created = 0
        self.total_resolved = 0

        self.lock = threading.RLock()

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_number(
        value,
        name,
        minimum=0,
        maximum=None,
    ):

        if isinstance(value, bool):
            raise ValueError(
                f"{name} must be numeric"
            )

        try:
            number = float(value)

        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                f"{name} must be numeric"
            )

        if not math.isfinite(number):
            raise ValueError(
                f"{name} must be finite"
            )

        if number < minimum:
            raise ValueError(
                f"{name} must be at least {minimum}"
            )

        if maximum is not None and number > maximum:
            raise ValueError(
                f"{name} cannot exceed {maximum}"
            )

        return number

    @classmethod
    def _validate_threshold(
        cls,
        value,
        name,
        maximum=None,
    ):

        return cls._validate_number(
            value,
            name,
            minimum=0.000001,
            maximum=maximum,
        )

    @classmethod
    def _validate_integer(
        cls,
        value,
        name,
        minimum=0,
    ):

        number = cls._validate_number(
            value,
            name,
            minimum=minimum,
        )

        if not number.is_integer():
            raise ValueError(
                f"{name} must be an integer"
            )

        return int(number)

    # =====================================
    # TIMESTAMP
    # =====================================

    @staticmethod
    def _now():

        return datetime.now(
            timezone.utc
        ).isoformat()

    # =====================================
    # NORMALIZE SNAPSHOT
    # =====================================

    def _normalize_snapshot(self, snapshot):

        if not isinstance(snapshot, dict):
            raise ValueError(
                "Snapshot must be a dictionary"
            )

        cpu = self._validate_number(
            snapshot.get(
                "cpu_percent",
                snapshot.get("cpu_usage", 0),
            ),
            "cpu_percent",
            maximum=100,
        )

        memory = self._validate_number(
            snapshot.get(
                "memory_percent",
                snapshot.get("memory_usage", 0),
            ),
            "memory_percent",
            maximum=100,
        )

        latency = self._validate_number(
            snapshot.get(
                "latency_ms",
                snapshot.get("average_latency_ms", 0),
            ),
            "latency_ms",
        )

        requests = self._validate_integer(
            snapshot.get(
                "requests",
                snapshot.get("total_requests", 0),
            ),
            "requests",
        )

        errors = self._validate_integer(
            snapshot.get(
                "errors",
                snapshot.get("failed_requests", 0),
            ),
            "errors",
        )

        if errors > requests:
            raise ValueError(
                "Errors cannot exceed total requests"
            )

        error_rate = (
            errors / requests * 100
            if requests > 0
            else 0.0
        )

        return {
            "cpu_percent": cpu,
            "memory_percent": memory,
            "latency_ms": latency,
            "error_rate": error_rate,
        }

    # =====================================
    # EVALUATE
    # =====================================

    def evaluate(self, snapshot):

        values = self._normalize_snapshot(
            snapshot
        )

        checks = {
            "cpu_percent": (
                values["cpu_percent"],
                "CPU usage is too high",
            ),
            "memory_percent": (
                values["memory_percent"],
                "Memory usage is too high",
            ),
            "latency_ms": (
                values["latency_ms"],
                "Request latency is too high",
            ),
            "error_rate": (
                values["error_rate"],
                "Request error rate is too high",
            ),
        }

        current_alerts = []
        resolved_alerts = []

        checked_at = self._now()

        with self.lock:

            self.total_evaluations += 1

            for metric, (value, message) in checks.items():

                threshold = self.thresholds[metric]

                if value >= threshold:

                    if metric not in self.active_alerts:

                        alert = self._create_alert(
                            metric,
                            value,
                            threshold,
                            message,
                        )

                        self.active_alerts[metric] = alert

                    else:

                        alert = self.active_alerts[metric]

                        alert["value"] = round(
                            value,
                            2,
                        )

                        alert["threshold"] = threshold

                        alert["last_updated"] = checked_at

                        alert["severity"] = (
                            "critical"
                            if value >= threshold * 1.2
                            else "warning"
                        )

                    current_alerts.append(
                        copy.deepcopy(alert)
                    )

                else:

                    if metric in self.active_alerts:

                        resolved = self.active_alerts.pop(
                            metric
                        )

                        resolved["resolved_at"] = checked_at
                        resolved["last_updated"] = checked_at
                        resolved["status"] = "resolved"

                        # Store resolved alerts in history.
                        self.alerts.append(
                            copy.deepcopy(resolved)
                        )

                        resolved_alerts.append(
                            copy.deepcopy(resolved)
                        )

                        self.total_resolved += 1

            return {

                "status": (
                    "warning"
                    if current_alerts
                    else "healthy"
                ),

                "alerts": copy.deepcopy(
                    current_alerts
                ),

                "resolved_alerts": copy.deepcopy(
                    resolved_alerts
                ),

                "active_alerts": len(
                    self.active_alerts
                ),

                "checked_at": checked_at,

            }

    # =====================================
    # CREATE ALERT
    # =====================================

    def _create_alert(
        self,
        metric,
        value,
        threshold,
        message,
    ):

        timestamp = self._now()

        alert = {

            "id": f"{metric}_{uuid.uuid4().hex}",

            "metric": metric,

            "value": round(
                value,
                2,
            ),

            "threshold": threshold,

            "message": message,

            "severity": (
                "critical"
                if value >= threshold * 1.2
                else "warning"
            ),

            "status": "active",

            "timestamp": timestamp,

            "last_updated": timestamp,

            "resolved_at": None,

        }

        self.total_alerts_created += 1

        logger.warning(
            "%s: %s (%.2f, threshold %.2f)",
            alert["severity"].upper(),
            message,
            value,
            threshold,
        )

        return alert

    # =====================================
    # ACTIVE ALERTS
    # =====================================

    def get_active_alerts(self):

        with self.lock:

            alerts = list(
                self.active_alerts.values()
            )

            return {

                "total": len(alerts),

                "alerts": copy.deepcopy(
                    alerts
                ),

            }

    # =====================================
    # HISTORY
    # =====================================

    def get_history(self, limit=100):

        limit = self._validate_integer(
            limit,
            "limit",
            minimum=1,
        )

        limit = min(
            limit,
            self.history_limit,
        )

        with self.lock:

            alerts = list(
                self.alerts
            )[-limit:]

            return {

                "total": len(self.alerts),

                "alerts": copy.deepcopy(
                    alerts
                ),

            }

    # =====================================
    # UPDATE THRESHOLD
    # =====================================

    def update_threshold(self, metric, value):

        with self.lock:

            if metric not in self.thresholds:
                raise ValueError(
                    f"Unknown metric: {metric}"
                )

            maximum = (
                100
                if metric in (
                    "cpu_percent",
                    "memory_percent",
                    "error_rate",
                )
                else None
            )

            value = self._validate_threshold(
                value,
                metric,
                maximum=maximum,
            )

            self.thresholds[metric] = value

            logger.info(
                "Alert threshold updated: %s = %s",
                metric,
                value,
            )

            return {

                "status": "success",

                "metric": metric,

                "threshold": value,

            }

    # =====================================
    # CLEAR HISTORY
    # =====================================

    def clear_history(self):

        with self.lock:

            self.alerts.clear()

            return {

                "status": "success",

                "message": "Alert history cleared",

                "active_alerts_preserved": len(
                    self.active_alerts
                ),

            }

    # =====================================
    # CLEAR ALL
    # =====================================

    def clear_all(self):

        with self.lock:

            self.alerts.clear()
            self.active_alerts.clear()

            return {

                "status": "success",

                "message": "All alerts cleared",

            }

    # =====================================
    # STATUS
    # =====================================

    def get_status(self):

        with self.lock:

            return {

                "thresholds": self.thresholds.copy(),

                "active_alerts": len(
                    self.active_alerts
                ),

                "total_alerts": len(
                    self.alerts
                ),

                "total_alerts_created": (
                    self.total_alerts_created
                ),

                "total_resolved": self.total_resolved,

                "total_evaluations": (
                    self.total_evaluations
                ),

                "history_limit": self.history_limit,

            }
