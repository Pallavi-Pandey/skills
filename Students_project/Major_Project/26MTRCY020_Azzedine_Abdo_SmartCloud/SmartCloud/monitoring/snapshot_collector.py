
import asyncio
import copy
import logging
import math
import time

from datetime import datetime, timezone

import psutil


logger = logging.getLogger("SmartCloud.SnapshotCollector")


class SnapshotCollector:

    def __init__(
        self,
        registry,
        analytics,
        interval=5,
        metrics_provider=None,
    ):

        self.registry = registry
        self.analytics = analytics

        self.interval = max(1, int(interval))
        self.metrics_provider = metrics_provider

        self.running = False
        self.task = None
        self.started_at = None

        self.total_snapshots = 0
        self.last_snapshot = None

        self._collection_lock = asyncio.Lock()
        self._lifecycle_lock = asyncio.Lock()

        self._cpu_initialized = False

    # =====================================
    # VALIDATE METRIC
    # =====================================

    @staticmethod
    def _number(value, default=0):

        if isinstance(value, bool):
            return default

        try:
            number = float(value)
        except (TypeError, ValueError):
            return default

        if not math.isfinite(number):
            return default

        return max(0.0, number)

    # =====================================
    # START
    # =====================================

    async def start(self):

        async with self._lifecycle_lock:

            if self.running and self.task and not self.task.done():
                return

            self.running = True
            self.started_at = datetime.now(
                timezone.utc
            ).isoformat()

            # Prime CPU measurement before collection.
            await asyncio.to_thread(
                psutil.cpu_percent,
                interval=None,
            )

            self._cpu_initialized = True

            self.task = asyncio.create_task(
                self._collection_loop(),
                name="smartcloud-snapshot-collector",
            )

            logger.info(
                "Snapshot collector started"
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
                "Snapshot collector stopped"
            )

    # =====================================
    # COLLECTION LOOP
    # =====================================

    async def _collection_loop(self):

        while self.running:

            started = time.monotonic()

            try:

                await self.collect_snapshot()

            except asyncio.CancelledError:
                raise

            except Exception:

                logger.exception(
                    "Snapshot collection failed"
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
    # GET REGISTRY SERVERS
    # =====================================

    async def _get_servers(self):

        result = self.registry.get_all_servers()

        if asyncio.iscoroutine(result):
            result = await result

        if not isinstance(result, list):
            raise TypeError(
                "Registry get_all_servers() must return a list"
            )

        return result

    # =====================================
    # GET EXTERNAL METRICS
    # =====================================

    async def _get_metrics(self):

        if not self.metrics_provider:
            return {}

        result = self.metrics_provider()

        if asyncio.iscoroutine(result):
            result = await result

        if not isinstance(result, dict):
            return {}

        return result

    # =====================================
    # COLLECT SNAPSHOT
    # =====================================

    async def collect_snapshot(self):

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

            cpu_percent = await asyncio.to_thread(
                psutil.cpu_percent,
                interval=None,
            )

            memory = await asyncio.to_thread(
                psutil.virtual_memory
            )

            metrics = await self._get_metrics()

            total_requests = self._number(
                metrics.get(
                    "total_requests",
                    metrics.get("requests", 0),
                )
            )

            errors = self._number(
                metrics.get(
                    "failed_requests",
                    metrics.get("errors", 0),
                )
            )

            latency = self._number(
                metrics.get(
                    "average_latency_ms",
                    metrics.get("latency_ms", 0),
                )
            )

            request_rate = self._number(
                metrics.get("request_rate", 0)
            )

            total_cost = self._number(
                metrics.get(
                    "total_cost",
                    metrics.get("cost", 0),
                )
            )

            snapshot = {
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(),

                "cpu_percent": round(
                    self._number(cpu_percent),
                    2,
                ),

                "memory_percent": round(
                    self._number(memory.percent),
                    2,
                ),

                "instances": len(servers),
                "active_instances": len(servers),

                "healthy_instances": healthy,
                "unhealthy_instances": (
                    len(servers) - healthy
                ),

                "private_instances": private_instances,
                "public_instances": public_instances,

                "total_requests": int(total_requests),
                "requests": int(total_requests),

                "errors": int(errors),
                "failed_requests": int(errors),

                "average_latency_ms": round(
                    latency,
                    2,
                ),

                "latency_ms": round(
                    latency,
                    2,
                ),

                "request_rate": round(
                    request_rate,
                    2,
                ),

                "total_cost": round(
                    total_cost,
                    6,
                ),

                "cost": round(
                    total_cost,
                    6,
                ),
            }

            # AnalyticsEngine provides record_metrics()
            # to accept a complete metrics dictionary.

            if hasattr(self.analytics, "record_metrics"):

                self.analytics.record_metrics(snapshot)

            else:

                # Backward compatibility.
                self.analytics.record_snapshot(
                    cpu_usage=snapshot["cpu_percent"],
                    memory_usage=snapshot["memory_percent"],
                    active_instances=snapshot["instances"],
                    healthy_instances=snapshot["healthy_instances"],
                    requests=snapshot["requests"],
                    latency_ms=snapshot["latency_ms"],
                    errors=snapshot["errors"],
                    cost=snapshot["cost"],
                )

            self.total_snapshots += 1

            self.last_snapshot = copy.deepcopy(
                snapshot
            )

            return copy.deepcopy(snapshot)

    # =====================================
    # STATUS
    # =====================================

    def get_status(self):

        return {
            "running": self.running,
            "interval": self.interval,
            "total_snapshots": self.total_snapshots,
            "started_at": self.started_at,
            "last_snapshot": copy.deepcopy(
                self.last_snapshot
            ),
        }
