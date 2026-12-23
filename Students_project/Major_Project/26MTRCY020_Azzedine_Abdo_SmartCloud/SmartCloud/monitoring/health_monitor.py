
import asyncio
import copy
import logging
import time

from urllib.parse import urljoin, urlparse

import aiohttp

from monitoring.config import HEALTH_CONFIG


logger = logging.getLogger("SmartCloud.HealthMonitor")


class HealthMonitor:

    def __init__(self, registry):

        self.registry = registry

        self.session = None

        self.running = False
        self.task = None

        self.failure_counts = {}
        self.recovery_counts = {}

        self.results = {}

        self.total_checks = 0
        self.failed_checks = 0
        self.skipped_checks = 0

        self.started_at = None

        self._lifecycle_lock = asyncio.Lock()
        self._check_lock = asyncio.Lock()

        self._semaphore = asyncio.Semaphore(
            HEALTH_CONFIG["max_concurrent_checks"]
        )

    # =====================================
    # START
    # =====================================

    async def start(self):

        async with self._lifecycle_lock:

            if not HEALTH_CONFIG.get("enabled", True):

                logger.info(
                    "Health monitoring is disabled"
                )

                return

            if self.running and self.task and not self.task.done():
                return

            timeout = aiohttp.ClientTimeout(
                total=HEALTH_CONFIG["request_timeout"]
            )

            connector = aiohttp.TCPConnector(
                limit=HEALTH_CONFIG["max_concurrent_checks"],
                enable_cleanup_closed=True,
            )

            self.session = aiohttp.ClientSession(
                timeout=timeout,
                connector=connector,
            )

            self.running = True
            self.started_at = time.monotonic()

            self.task = asyncio.create_task(
                self.monitor_loop(),
                name="smartcloud-health-monitor",
            )

            logger.info(
                "Health Monitor started"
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

            if self.session:

                if not self.session.closed:
                    await self.session.close()

                self.session = None

            logger.info(
                "Health Monitor stopped"
            )

    # =====================================
    # MAINTENANCE DETECTION
    # =====================================

    @staticmethod
    def is_maintenance(server):

        if server.get("maintenance", False):
            return True

        if server.get("draining", False):
            return True

        message = str(
            server.get("health_message", "")
        ).lower()

        return (
            "draining" in message
            or "rolling update" in message
            or "maintenance" in message
        )

    # =====================================
    # GET SERVER
    # =====================================

    async def _get_server(self, server_id):

        result = self.registry.get_server(server_id)

        if asyncio.iscoroutine(result):
            result = await result

        return result

    # =====================================
    # GET ALL SERVERS
    # =====================================

    async def _get_all_servers(self):

        result = self.registry.get_all_servers()

        if asyncio.iscoroutine(result):
            result = await result

        if not isinstance(result, list):
            raise TypeError(
                "Registry must return a list of servers"
            )

        return result

    # =====================================
    # BUILD HEALTH URL
    # =====================================

    @staticmethod
    def _build_health_url(server):

        base_url = server.get("url")

        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError(
                "Invalid server URL"
            )

        parsed = urlparse(base_url)

        if parsed.scheme not in ("http", "https"):
            raise ValueError(
                "Server URL must use HTTP or HTTPS"
            )

        if not parsed.netloc:
            raise ValueError(
                "Server URL has no hostname"
            )

        endpoint = HEALTH_CONFIG["health_endpoint"]

        return urljoin(
            base_url.rstrip("/") + "/",
            endpoint.lstrip("/"),
        )

    # =====================================
    # CHECK SERVER
    # =====================================

    async def check_server(self, server):

        server_id = server.get("id")

        if not server_id:
            raise ValueError(
                "Server ID is required"
            )

        async with self._semaphore:

            current = await self._get_server(server_id)

            if not current:
                self.skipped_checks += 1

                return {
                    "id": server_id,
                    "healthy": False,
                    "maintenance": False,
                    "status_code": None,
                    "latency_ms": 0,
                    "message": "Server no longer exists",
                }

            if self.is_maintenance(current):

                self.skipped_checks += 1

                result = {
                    "id": server_id,
                    "healthy": False,
                    "maintenance": True,
                    "status_code": None,
                    "latency_ms": 0,
                    "message": "Instance is draining for maintenance",
                }

                self.results[server_id] = result

                return result

            if not self.session or self.session.closed:

                raise RuntimeError(
                    "Health Monitor HTTP session is unavailable"
                )

            try:

                health_url = self._build_health_url(current)

            except ValueError as error:

                result = await self.mark_failure(
                    server_id,
                    str(error),
                    0,
                )

                self._record_result(server_id, result)

                return result

            started = time.perf_counter()

            try:

                async with self.session.get(
                    health_url
                ) as response:

                    latency = (
                        time.perf_counter() - started
                    ) * 1000

                    if response.status == 200:

                        result = await self._mark_success(
                            server_id,
                            response.status,
                            latency,
                        )

                    else:

                        result = await self.mark_failure(
                            server_id,
                            f"HTTP {response.status}",
                            latency,
                        )

            except asyncio.CancelledError:
                raise

            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                OSError,
                RuntimeError,
            ) as error:

                latency = (
                    time.perf_counter() - started
                ) * 1000

                result = await self.mark_failure(
                    server_id,
                    str(error),
                    latency,
                )

            self._record_result(server_id, result)

            return result

    # =====================================
    # RECORD RESULT
    # =====================================

    def _record_result(self, server_id, result):

        self.results[server_id] = copy.deepcopy(result)

        self.total_checks += 1

        if not result.get("healthy", False):
            self.failed_checks += 1

    # =====================================
    # MARK SUCCESS
    # =====================================

    async def _mark_success(
        self,
        server_id,
        status_code,
        latency,
    ):

        current = await self._get_server(server_id)

        if not current:
            return {
                "id": server_id,
                "healthy": False,
                "maintenance": False,
                "status_code": status_code,
                "latency_ms": round(latency, 2),
                "message": "Server no longer exists",
            }

        if self.is_maintenance(current):

            self.skipped_checks += 1

            return {
                "id": server_id,
                "healthy": False,
                "maintenance": True,
                "status_code": status_code,
                "latency_ms": round(latency, 2),
                "message": "Instance is draining for maintenance",
            }

        self.failure_counts[server_id] = 0

        self.recovery_counts[server_id] = (
            self.recovery_counts.get(server_id, 0) + 1
        )

        registry_healthy = bool(
            current.get("healthy", False)
        )

        recovery_threshold = HEALTH_CONFIG[
            "recovery_threshold"
        ]

        should_recover = (
            not registry_healthy
            and HEALTH_CONFIG.get("auto_recovery", True)
            and self.recovery_counts[server_id] >= recovery_threshold
        )

        if should_recover:

            # Re-read state immediately before changing health.
            current = await self._get_server(server_id)

            if current and not self.is_maintenance(current):

                await self.registry.set_health(
                    server_id,
                    True,
                    "Health check recovery successful",
                )

                self.recovery_counts[server_id] = 0

                registry_healthy = True

        elif registry_healthy:

            self.recovery_counts[server_id] = 0

        return {
            "id": server_id,
            "healthy": registry_healthy,
            "maintenance": False,
            "status_code": status_code,
            "latency_ms": round(latency, 2),
            "message": (
                "Server responding"
                if registry_healthy
                else "Server responding; waiting for recovery threshold"
            ),
            "recovery_count": self.recovery_counts.get(
                server_id,
                0,
            ),
        }

    # =====================================
    # MARK FAILURE
    # =====================================

    async def mark_failure(
        self,
        server_id,
        message,
        latency,
    ):

        current = await self._get_server(server_id)

        if not current:

            return {
                "id": server_id,
                "healthy": False,
                "maintenance": False,
                "status_code": None,
                "latency_ms": round(latency, 2),
                "message": "Server no longer exists",
            }

        if self.is_maintenance(current):

            self.skipped_checks += 1

            return {
                "id": server_id,
                "healthy": False,
                "maintenance": True,
                "status_code": None,
                "latency_ms": round(latency, 2),
                "message": "Instance is draining for maintenance",
            }

        self.failure_counts[server_id] = (
            self.failure_counts.get(server_id, 0) + 1
        )

        self.recovery_counts[server_id] = 0

        failure_threshold = HEALTH_CONFIG[
            "failure_threshold"
        ]

        if (
            self.failure_counts[server_id]
            >= failure_threshold
        ):

            current = await self._get_server(server_id)

            if current and not self.is_maintenance(current):

                await self.registry.set_health(
                    server_id,
                    False,
                    message,
                )

        return {
            "id": server_id,
            "healthy": False,
            "maintenance": False,
            "status_code": None,
            "latency_ms": round(latency, 2),
            "message": str(message),
            "failure_count": self.failure_counts[server_id],
        }

    # =====================================
    # CHECK ALL INSTANCES
    # =====================================

    async def check_all(self):

        async with self._check_lock:

            servers = await self._get_all_servers()

            if not servers:
                return []

            results = await asyncio.gather(
                *[
                    self.check_server(server)
                    for server in servers
                ],
                return_exceptions=True,
            )

            output = []

            for server, result in zip(servers, results):

                if isinstance(result, BaseException):

                    if isinstance(
                        result,
                        asyncio.CancelledError,
                    ):
                        raise result

                    logger.error(
                        "Health check failed for %s: %s",
                        server.get("id"),
                        result,
                    )

                    output.append({
                        "id": server.get("id"),
                        "healthy": False,
                        "maintenance": False,
                        "status_code": None,
                        "latency_ms": 0,
                        "message": str(result),
                    })

                else:
                    output.append(result)

            return output

    # =====================================
    # MONITOR LOOP
    # =====================================

    async def monitor_loop(self):

        while self.running:

            started = time.monotonic()

            try:

                await self.check_all()

            except asyncio.CancelledError:
                raise

            except Exception:

                logger.exception(
                    "Health monitoring error"
                )

            elapsed = time.monotonic() - started

            delay = max(
                0,
                HEALTH_CONFIG["check_interval"] - elapsed,
            )

            try:
                await asyncio.sleep(delay)

            except asyncio.CancelledError:
                raise

    # =====================================
    # STATUS
    # =====================================

    async def get_status(self):

        servers = await self._get_all_servers()

        healthy = sum(
            1
            for server in servers
            if server.get("healthy", False)
        )

        maintenance = sum(
            1
            for server in servers
            if self.is_maintenance(server)
        )

        return {
            "status": (
                "running"
                if self.running
                else "stopped"
            ),

            "enabled": HEALTH_CONFIG.get(
                "enabled",
                True,
            ),

            "total_instances": len(servers),

            "healthy_instances": healthy,

            "unhealthy_instances": (
                len(servers) - healthy - maintenance
            ),

            "maintenance_instances": maintenance,

            "total_checks": self.total_checks,

            "failed_checks": self.failed_checks,

            "skipped_checks": self.skipped_checks,

            "uptime_seconds": (
                round(
                    time.monotonic() - self.started_at,
                    2,
                )
                if self.started_at is not None
                else 0
            ),

            "instances": [
                {
                    **server,
                    "last_result": copy.deepcopy(
                        self.results.get(server["id"])
                    ),
                }
                for server in servers
            ],
        }
