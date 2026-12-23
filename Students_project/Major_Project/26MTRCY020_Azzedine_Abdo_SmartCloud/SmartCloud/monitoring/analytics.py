
import copy
import math
import statistics
from datetime import datetime, timedelta, timezone
from collections import deque


class AnalyticsEngine:

    def __init__(self, max_snapshots=10000):

        if (
            isinstance(max_snapshots, bool)
            or not isinstance(max_snapshots, int)
            or max_snapshots < 1
        ):
            raise ValueError(
                "max_snapshots must be a positive integer"
            )

        self.max_snapshots = max_snapshots
        self.snapshots = deque(maxlen=max_snapshots)

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _number(value, name, minimum=0, maximum=None):

        if isinstance(value, bool):
            raise ValueError(f"{name} must be numeric")

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be numeric")

        if not math.isfinite(number):
            raise ValueError(f"{name} must be finite")

        if number < minimum:
            raise ValueError(
                f"{name} cannot be less than {minimum}"
            )

        if maximum is not None and number > maximum:
            raise ValueError(
                f"{name} cannot exceed {maximum}"
            )

        return number

    @classmethod
    def _integer(cls, value, name, minimum=0):

        number = cls._number(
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
    # RECORD SNAPSHOT
    # =====================================

    def record_snapshot(
        self,
        cpu_usage=0,
        memory_usage=0,
        active_instances=0,
        healthy_instances=0,
        requests=0,
        latency_ms=0,
        errors=0,
        cost=0,
        **extra,
    ):

        cpu_usage = self._number(
            cpu_usage,
            "cpu_usage",
            maximum=100,
        )

        memory_usage = self._number(
            memory_usage,
            "memory_usage",
            maximum=100,
        )

        active_instances = self._integer(
            active_instances,
            "active_instances",
        )

        healthy_instances = self._integer(
            healthy_instances,
            "healthy_instances",
        )

        requests = self._integer(
            requests,
            "requests",
        )

        errors = self._integer(
            errors,
            "errors",
        )

        latency_ms = self._number(
            latency_ms,
            "latency_ms",
        )

        cost = self._number(
            cost,
            "cost",
        )

        if healthy_instances > active_instances:
            raise ValueError(
                "healthy_instances cannot exceed active_instances"
            )

        if errors > requests:
            raise ValueError(
                "errors cannot exceed requests"
            )

        snapshot = {
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "cpu_usage": round(cpu_usage, 2),
            "memory_usage": round(memory_usage, 2),

            "active_instances": active_instances,
            "healthy_instances": healthy_instances,

            "requests": requests,
            "latency_ms": round(latency_ms, 2),
            "errors": errors,
            "cost": round(cost, 6),
        }

        # Compatible aliases for monitoring components.

        snapshot.update({
            "cpu_percent": snapshot["cpu_usage"],
            "memory_percent": snapshot["memory_usage"],
            "instances": snapshot["active_instances"],
            "average_latency_ms": snapshot["latency_ms"],
            "total_requests": snapshot["requests"],
            "failed_requests": snapshot["errors"],
            "total_cost": snapshot["cost"],
        })

        self.snapshots.append(snapshot)

        return copy.deepcopy(snapshot)

    # =====================================
    # SNAPSHOT NORMALIZATION
    # =====================================

    @staticmethod
    def _normalize_snapshot(snapshot):

        if not isinstance(snapshot, dict):
            raise ValueError(
                "Snapshot must be a dictionary"
            )

        return {
            "cpu_usage": snapshot.get(
                "cpu_usage",
                snapshot.get("cpu_percent", 0),
            ),
            "memory_usage": snapshot.get(
                "memory_usage",
                snapshot.get("memory_percent", 0),
            ),
            "active_instances": snapshot.get(
                "active_instances",
                snapshot.get("instances", 0),
            ),
            "healthy_instances": snapshot.get(
                "healthy_instances",
                snapshot.get("healthy", 0),
            ),
            "requests": snapshot.get(
                "requests",
                snapshot.get("total_requests", 0),
            ),
            "latency_ms": snapshot.get(
                "latency_ms",
                snapshot.get("average_latency_ms", 0),
            ),
            "errors": snapshot.get(
                "errors",
                snapshot.get("failed_requests", 0),
            ),
            "cost": snapshot.get(
                "cost",
                snapshot.get("total_cost", 0),
            ),
        }

    # =====================================
    # RECORD SNAPSHOT DICTIONARY
    # =====================================

    def record_metrics(self, metrics):

        normalized = self._normalize_snapshot(metrics)

        return self.record_snapshot(**normalized)

    # =====================================
    # GET SNAPSHOTS
    # =====================================

    def get_snapshots(self, limit=100):

        limit = self._integer(
            limit,
            "limit",
            minimum=1,
        )

        limit = min(limit, self.max_snapshots)

        return copy.deepcopy(
            list(self.snapshots)[-limit:]
        )

    # =====================================
    # PERCENTILE
    # =====================================

    @staticmethod
    def percentile(values, percentile=95):

        if not values:
            return 0

        percentile = float(percentile)

        if not math.isfinite(percentile):
            raise ValueError(
                "Percentile must be finite"
            )

        if not 0 <= percentile <= 100:
            raise ValueError(
                "Percentile must be between 0 and 100"
            )

        ordered = sorted(float(value) for value in values)

        if not all(math.isfinite(value) for value in ordered):
            raise ValueError(
                "Percentile values must be finite"
            )

        if len(ordered) == 1:
            return round(ordered[0], 2)

        position = (
            (len(ordered) - 1)
            * percentile / 100
        )

        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)

        fraction = position - lower

        result = (
            ordered[lower] * (1 - fraction)
            + ordered[upper] * fraction
        )

        return round(result, 2)

    # =====================================
    # SUMMARY
    # =====================================

    def get_summary(self):

        snapshots = list(self.snapshots)

        if not snapshots:
            return {
                "status": "empty",
                "message": "No analytics data available",
            }

        cpu = [x["cpu_usage"] for x in snapshots]
        memory = [x["memory_usage"] for x in snapshots]
        latency = [x["latency_ms"] for x in snapshots]
        instances = [x["active_instances"] for x in snapshots]

        total_requests = sum(
            x["requests"] for x in snapshots
        )

        total_errors = sum(
            x["errors"] for x in snapshots
        )

        total_cost = sum(
            x["cost"] for x in snapshots
        )

        return {
            "status": "success",
            "samples": len(snapshots),

            "total_requests": total_requests,
            "total_errors": total_errors,

            "error_rate": round(
                total_errors / total_requests * 100
                if total_requests else 0,
                2,
            ),

            "average_cpu": round(statistics.mean(cpu), 2),
            "maximum_cpu": round(max(cpu), 2),
            "minimum_cpu": round(min(cpu), 2),

            "average_memory": round(
                statistics.mean(memory), 2
            ),
            "maximum_memory": round(max(memory), 2),

            "average_latency_ms": round(
                statistics.mean(latency), 2
            ),
            "maximum_latency_ms": round(max(latency), 2),

            "p95_latency_ms": self.percentile(
                latency, 95
            ),
            "p99_latency_ms": self.percentile(
                latency, 99
            ),

            "average_instances": round(
                statistics.mean(instances), 2
            ),
            "maximum_instances": max(instances),
            "minimum_instances": min(instances),

            "total_cost": round(total_cost, 4),
        }

    # =====================================
    # TIME SERIES
    # =====================================

    def get_time_series(self, limit=100):

        snapshots = self.get_snapshots(limit)

        return {
            "timestamps": [
                item["timestamp"] for item in snapshots
            ],
            "cpu": [
                item["cpu_usage"] for item in snapshots
            ],
            "memory": [
                item["memory_usage"] for item in snapshots
            ],
            "instances": [
                item["active_instances"] for item in snapshots
            ],
            "healthy_instances": [
                item["healthy_instances"] for item in snapshots
            ],
            "requests": [
                item["requests"] for item in snapshots
            ],
            "latency": [
                item["latency_ms"] for item in snapshots
            ],
            "errors": [
                item["errors"] for item in snapshots
            ],
            "cost": [
                item["cost"] for item in snapshots
            ],
        }

    # =====================================
    # FILTER BY TIME
    # =====================================

    def get_recent_snapshots(self, minutes=60):

        minutes = self._integer(
            minutes,
            "minutes",
            minimum=1,
        )

        minutes = min(minutes, 10080)

        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(minutes=minutes)
        )

        results = []

        for snapshot in self.snapshots:

            try:
                timestamp = datetime.fromisoformat(
                    snapshot["timestamp"]
                )

                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(
                        tzinfo=timezone.utc
                    )

                if timestamp >= cutoff:
                    results.append(snapshot)

            except (ValueError, TypeError):
                continue

        return copy.deepcopy(results)

    # =====================================
    # PERFORMANCE REPORT
    # =====================================

    def get_performance_report(self):

        if not self.snapshots:
            return {
                "status": "empty",
                "message": "No performance data available",
            }

        summary = self.get_summary()

        return {
            "status": "success",

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "performance": {
                "average_latency_ms": summary[
                    "average_latency_ms"
                ],
                "p95_latency_ms": summary[
                    "p95_latency_ms"
                ],
                "p99_latency_ms": summary[
                    "p99_latency_ms"
                ],
                "error_rate": summary["error_rate"],
                "average_cpu": summary["average_cpu"],
                "average_memory": summary["average_memory"],
            },

            "capacity": {
                "average_instances": summary[
                    "average_instances"
                ],
                "maximum_instances": summary[
                    "maximum_instances"
                ],
                "minimum_instances": summary[
                    "minimum_instances"
                ],
            },

            "usage": {
                "total_requests": summary[
                    "total_requests"
                ],
                "total_errors": summary[
                    "total_errors"
                ],
                "total_cost": summary["total_cost"],
            },
        }

    # =====================================
    # CLEAR ANALYTICS
    # =====================================

    def clear(self):

        self.snapshots.clear()

        return {
            "status": "success",
            "message": "Analytics cleared",
        }
