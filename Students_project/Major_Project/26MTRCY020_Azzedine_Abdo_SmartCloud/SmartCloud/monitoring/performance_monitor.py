
import asyncio
import copy
import logging
import math
import time

from collections import deque
from datetime import datetime, timezone

import psutil


logger = logging.getLogger("SmartCloud.PerformanceMonitor")


class PerformanceMonitor:

    def __init__(
        self,
        registry,
        analytics=None,
        interval=5,
        history_limit=500,
    ):

        self.registry = registry
        self.analytics = analytics

        self.interval = max(1, int(interval))
        self.history_limit = max(1, int(history_limit))

        self.running = False
        self.task = None
        self.started_at = None

        self.history = deque(
            maxlen=self.history_limit
        )

        self.last_result = None
        self.total_samples = 0

        self._lifecycle_lock = asyncio.Lock()
        self._collection_lock = asyncio.Lock()

    # =====================================
    # START
    # =====================================

    async def start(self):

        async with self._lifecycle_lock:

            if self.running and self.task and not self.task.done():
                return

            self.running = True
            self.started_at = time.monotonic()

            # Initialize CPU sampling.
            await asyncio.to_thread(
                psutil.cpu_percent,
                interval=None,
            )

            self.task = asyncio.create_task(
                self._monitor_loop(),
                name="smartcloud-performance-monitor",
            )

            logger.info(
                "Performance monitor started"
            )

    # =====================================
    # STOP
    # =====================================

    async def stop(self):

        async with self._lifecycle_lock:

            self.running = False

            task = self.task
            self.task = None

            if task and not task.done():

                task.cancel()

                try:
                    await task

                except asyncio.CancelledError:
                    pass

            logger.info(
                "Performance monitor stopped"
            )

    # =====================================
    # MONITOR LOOP
    # =====================================

    async def _monitor_loop(self):

        while self.running:

            started = time.monotonic()

            try:

                await self.collect_metrics()

            except asyncio.CancelledError:
                raise

            except Exception:

                logger.exception(
                    "Performance monitoring failed"
                )

            elapsed = time.monotonic() - started

            delay = max(
                0,
                self.interval - elapsed,
            )

            try:
                await asyncio.sleep(delay)

            except asyncio.CancelledError:
                raise

    # =====================================
    # GET SERVERS
    # =====================================

    async def _get_servers(self):

        result = self.registry.get_all_servers()

        if asyncio.iscoroutine(result):
            result = await result

        if not isinstance(result, list):
            raise TypeError(
                "Registry must return a list of servers"
            )

        return result

    # =====================================
    # COLLECT METRICS
    # =====================================

    async def collect_metrics(self):

        async with self._collection_lock:

            servers = await self._get_servers()

            healthy = sum(
                1
                for server in servers
                if server.get("healthy", False)
            )

            private_instances = sum(
                1
                for server in servers
                if server.get("pool") == "private"
            )

            public_instances = sum(
                1
                for server in servers
                if server.get("pool") == "public"
            )

            cpu = await asyncio.to_thread(
                psutil.cpu_percent,
                interval=None,
            )

            memory = await asyncio.to_thread(
                psutil.virtual_memory
            )

            metrics = {
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(),

                "cpu_percent": round(
                    self._safe_number(cpu),
                    2,
                ),

                "memory_percent": round(
                    self._safe_number(memory.percent),
                    2,
                ),

                "memory_used_mb": round(
                    self._safe_number(
                        memory.used / (1024 * 1024)
                    ),
                    2,
                ),

                "memory_available_mb": round(
                    self._safe_number(
                        memory.available / (1024 * 1024)
                    ),
                    2,
                ),

                "total_instances": len(servers),

                "healthy_instances": healthy,

                "unhealthy_instances": (
                    len(servers) - healthy
                ),

                "private_instances": private_instances,

                "public_instances": public_instances,
            }

            # Keep historical records isolated from callers.
            self.history.append(
                copy.deepcopy(metrics)
            )

            self.last_result = copy.deepcopy(
                metrics
            )

            self.total_samples += 1

            # AnalyticsEngine accepts dictionary metrics
            # through record_metrics().
            if self.analytics:

                if hasattr(self.analytics, "record_metrics"):

                    self.analytics.record_metrics(metrics)

                else:

                    # Backward compatibility.
                    self.analytics.record_snapshot(
                        cpu_usage=metrics["cpu_percent"],
                        memory_usage=metrics["memory_percent"],
                        active_instances=metrics["total_instances"],
                        healthy_instances=metrics["healthy_instances"],
                    )

            return copy.deepcopy(metrics)

    # =====================================
    # SAFE NUMBER
    # =====================================

    @staticmethod
    def _safe_number(value):

        try:
            number = float(value)

            if not math.isfinite(number):
                return 0.0

            return max(0.0, number)

        except (TypeError, ValueError):
            return 0.0

    # =====================================
    # GET HISTORY
    # =====================================

    def get_history(self, limit=100):

        if isinstance(limit, bool):
            raise ValueError(
                "limit must be a positive integer"
            )

        try:
            limit = int(limit)
        except (TypeError, ValueError):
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

        records = list(self.history)[-limit:]

        return {
            "total": len(self.history),
            "records": copy.deepcopy(records),
        }

    # =====================================
    # STATUS
    # =====================================

    def get_status(self):

        uptime = (
            round(
                time.monotonic() - self.started_at,
                2,
            )
            if self.started_at is not None
            else 0
        )

        return {
            "running": self.running,
            "interval": self.interval,
            "total_samples": self.total_samples,
            "uptime_seconds": uptime,
            "last_result": copy.deepcopy(
                self.last_result
            ),
        }
