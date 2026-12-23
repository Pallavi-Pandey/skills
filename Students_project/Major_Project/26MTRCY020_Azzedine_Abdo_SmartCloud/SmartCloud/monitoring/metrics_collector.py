
import asyncio
import copy
import logging
import math
import time

from collections import deque
from datetime import datetime, timezone


logger = logging.getLogger("SmartCloud.MetricsCollector")


class MetricsCollector:

    def __init__(self, history_limit=1000):

        if isinstance(history_limit, bool):
            raise ValueError(
                "history_limit must be a positive integer"
            )

        try:
            history_limit = int(history_limit)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "history_limit must be a positive integer"
            )

        if history_limit < 1:
            raise ValueError(
                "history_limit must be at least 1"
            )

        self.lock = asyncio.Lock()

        self.history_limit = history_limit

        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0

        self.total_latency_ms = 0.0

        self.min_latency_ms = None
        self.max_latency_ms = 0.0

        self.started_at = time.monotonic()

        self.request_history = deque(
            maxlen=self.history_limit
        )

        self.status_codes = {}

        self.server_requests = {}

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_latency(latency_ms):

        if isinstance(latency_ms, bool):
            raise ValueError(
                "latency_ms must be a finite number"
            )

        try:
            latency_ms = float(latency_ms)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "latency_ms must be a finite number"
            )

        if not math.isfinite(latency_ms):
            raise ValueError(
                "latency_ms must be finite"
            )

        if latency_ms < 0:
            raise ValueError(
                "latency_ms cannot be negative"
            )

        return latency_ms

    @staticmethod
    def _validate_status_code(status_code):

        if isinstance(status_code, bool):
            raise ValueError(
                "status_code must be an integer"
            )

        try:
            converted = int(status_code)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "status_code must be an integer"
            )

        if isinstance(status_code, float):

            if not math.isfinite(status_code):
                raise ValueError(
                    "status_code must be finite"
                )

            if status_code != converted:
                raise ValueError(
                    "status_code must be an integer"
                )

        if not 100 <= converted <= 599:
            raise ValueError(
                "status_code must be between 100 and 599"
            )

        return converted

    @staticmethod
    def _validate_server_id(server_id):

        if server_id is None:
            return None

        if not isinstance(server_id, str):
            raise ValueError(
                "server_id must be a string or None"
            )

        server_id = server_id.strip()

        if not server_id:
            return None

        if len(server_id) > 200:
            raise ValueError(
                "server_id is too long"
            )

        return server_id

    # =====================================
    # RECORD REQUEST
    # =====================================

    async def record_request(
        self,
        latency_ms,
        status_code=200,
        server_id=None,
    ):

        latency_ms = self._validate_latency(
            latency_ms
        )

        status_code = self._validate_status_code(
            status_code
        )

        server_id = self._validate_server_id(
            server_id
        )

        successful = (
            200 <= status_code < 400
        )

        timestamp = datetime.now(
            timezone.utc
        ).isoformat()

        monotonic_timestamp = time.monotonic()

        record = {
            "timestamp": timestamp,
            "latency_ms": round(latency_ms, 2),
            "status_code": status_code,
            "server_id": server_id,
            "successful": successful,
        }

        async with self.lock:

            self.total_requests += 1

            self.total_latency_ms += latency_ms

            if successful:

                self.successful_requests += 1

            else:

                self.failed_requests += 1

            if self.min_latency_ms is None:

                self.min_latency_ms = latency_ms

            else:

                self.min_latency_ms = min(
                    self.min_latency_ms,
                    latency_ms,
                )

            self.max_latency_ms = max(
                self.max_latency_ms,
                latency_ms,
            )

            self.status_codes[status_code] = (
                self.status_codes.get(
                    status_code,
                    0,
                ) + 1
            )

            if server_id is not None:

                self.server_requests[server_id] = (
                    self.server_requests.get(
                        server_id,
                        0,
                    ) + 1
                )

            self.request_history.append({

                **record,

                "_monotonic_timestamp": (
                    monotonic_timestamp
                ),

            })

    # =====================================
    # REQUEST RATE
    # =====================================

    def _get_recent_request_rate(self, now):

        cutoff = now - 60.0

        recent_requests = sum(
            1
            for record in self.request_history
            if record["_monotonic_timestamp"] >= cutoff
        )

        elapsed = min(
            max(now - self.started_at, 0.001),
            60.0,
        )

        return round(
            recent_requests / elapsed,
            2,
        )

    # =====================================
    # GET SUMMARY
    # =====================================

    async def get_summary(self):

        async with self.lock:

            now = time.monotonic()

            elapsed = max(
                now - self.started_at,
                0.001,
            )

            average_latency = (

                self.total_latency_ms
                / self.total_requests

                if self.total_requests

                else 0.0
            )

            error_rate = (
                self.failed_requests
                / max(self.total_requests, 1)
                * 100
            )

            lifetime_request_rate = (
                self.total_requests / elapsed
            )

            recent_request_rate = (
                self._get_recent_request_rate(now)
            )

            return {

                "total_requests": self.total_requests,

                "successful_requests": (
                    self.successful_requests
                ),

                "failed_requests": (
                    self.failed_requests
                ),

                "average_latency_ms": round(
                    average_latency,
                    2,
                ),

                "min_latency_ms": round(
                    self.min_latency_ms
                    if self.min_latency_ms is not None
                    else 0.0,
                    2,
                ),

                "max_latency_ms": round(
                    self.max_latency_ms,
                    2,
                ),

                "request_rate": round(
                    lifetime_request_rate,
                    2,
                ),

                "requests_per_second": (
                    recent_request_rate
                ),

                "error_rate": round(
                    error_rate,
                    2,
                ),

                "status_codes": copy.deepcopy(
                    self.status_codes
                ),

                "server_requests": copy.deepcopy(
                    self.server_requests
                ),

                "uptime_seconds": round(
                    elapsed,
                    2,
                ),

                "history_size": len(
                    self.request_history
                ),

                "history_limit": self.history_limit,

            }

    # =====================================
    # GET HISTORY
    # =====================================

    async def get_history(self, limit=100):

        if isinstance(limit, bool):
            raise ValueError(
                "limit must be a positive integer"
            )

        try:
            limit = int(limit)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "limit must be a positive integer"
            )

        if limit < 1:
            raise ValueError(
                "limit must be at least 1"
            )

        limit = min(
            limit,
            self.history_limit,
        )

        async with self.lock:

            records = list(
                self.request_history
            )[-limit:]

            # Hide internal monotonic timestamps.
            public_records = [

                {
                    key: value
                    for key, value in record.items()
                    if not key.startswith("_")
                }

                for record in records
            ]

            return {

                "total": len(
                    self.request_history
                ),

                "returned": len(
                    public_records
                ),

                "records": copy.deepcopy(
                    public_records
                ),

            }

    # =====================================
    # GET SERVER STATISTICS
    # =====================================

    async def get_server_statistics(self):

        async with self.lock:

            return {
                "total_servers": len(
                    self.server_requests
                ),

                "servers": copy.deepcopy(
                    self.server_requests
                ),
            }

    # =====================================
    # RESET
    # =====================================

    async def reset(self):

        async with self.lock:

            self.total_requests = 0
            self.successful_requests = 0
            self.failed_requests = 0

            self.total_latency_ms = 0.0

            self.min_latency_ms = None
            self.max_latency_ms = 0.0

            self.started_at = time.monotonic()

            self.request_history.clear()

            self.status_codes.clear()

            self.server_requests.clear()

        logger.info(
            "Metrics reset"
        )

        return {
            "status": "success",
            "message": "Metrics have been reset",
        }
