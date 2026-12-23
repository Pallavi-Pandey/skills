
import asyncio
import logging
import math
import time

import psutil

from autoscaler.config import CONFIG


logger = logging.getLogger("SmartCloud.AutoScaler")


class AutoScaler:

    def __init__(
        self,
        registry,
        scale_out_callback,
        scale_in_callback,
    ):

        self.registry = registry

        self.scale_out_callback = scale_out_callback
        self.scale_in_callback = scale_in_callback

        self.high_load_since = None
        self.low_load_since = None

        self.last_scaling_time = 0

        self.running = False
        self.task = None

        self.scaling_lock = asyncio.Lock()

        self._cpu_primed = False

        self.status = {
            "enabled": False,
            "cpu_usage": 0.0,
            "decision": "idle",
            "last_action": None,
            "last_action_time": None,
            "scale_out_count": 0,
            "scale_in_count": 0,
            "private_instances": 0,
            "public_instances": 0,
            "total_instances": 0,
            "healthy_instances": 0,
            "unhealthy_instances": 0,
            "evaluation_elapsed": 0,
            "cooldown_remaining": 0,
            "last_error": None,
        }

    # =====================================
    # CONFIGURATION
    # =====================================

    def scaling_enabled(self):

        return (
            CONFIG.get("enable_scaling", True)
            and self.status["enabled"]
        )

    # =====================================
    # CPU MONITORING
    # =====================================

    async def get_cpu_usage(self):

        if not CONFIG.get(
            "enable_cpu_monitoring",
            True,
        ):

            return None

        if not self._cpu_primed:

            await asyncio.to_thread(
                psutil.cpu_percent,
                interval=None,
            )

            self._cpu_primed = True

            return 0.0

        usage = await asyncio.to_thread(
            psutil.cpu_percent,
            interval=None,
        )

        usage = float(usage)

        if not math.isfinite(usage):
            raise ValueError("Invalid CPU measurement")

        return max(
            0.0,
            min(100.0, usage),
        )

    # =====================================
    # INSTANCE COUNTS
    # =====================================

    async def get_instance_counts(self):

        servers = await self.registry.get_all_servers()

        active = [
            server for server in servers
            if not server.get("draining", False)
        ]

        private_instances = [
            server for server in active
            if server.get("pool") == "private"
        ]

        public_instances = [
            server for server in active
            if server.get("pool") == "public"
        ]

        healthy = [
            server for server in active
            if server.get("healthy", False)
        ]

        unhealthy = [
            server for server in active
            if not server.get("healthy", False)
        ]

        return {
            "private": len(private_instances),
            "public": len(public_instances),
            "total": len(active),
            "healthy": len(healthy),
            "unhealthy": len(unhealthy),
            "healthy_private": sum(
                1 for server in private_instances
                if server.get("healthy", False)
            ),
            "healthy_public": sum(
                1 for server in public_instances
                if server.get("healthy", False)
            ),
        }

    # =====================================
    # UPDATE STATUS
    # =====================================

    async def update_instance_status(self):

        counts = await self.get_instance_counts()

        self.status.update({
            "private_instances": counts["private"],
            "public_instances": counts["public"],
            "total_instances": counts["total"],
            "healthy_instances": counts["healthy"],
            "unhealthy_instances": counts["unhealthy"],
        })

        return counts

    # =====================================
    # CPU VALIDATION
    # =====================================

    @staticmethod
    def _validate_cpu(cpu_usage):

        if isinstance(cpu_usage, bool):
            raise ValueError("CPU usage must be numeric")

        cpu_usage = float(cpu_usage)

        if not math.isfinite(cpu_usage):
            raise ValueError("CPU usage must be finite")

        return max(
            0.0,
            min(100.0, cpu_usage),
        )

    # =====================================
    # SCALE OUT
    # =====================================

    async def perform_scale_out(self, counts=None):

        counts = await self.update_instance_status()

        private_max = int(CONFIG["max_instances"])

        public_max = int(
            CONFIG.get("public_pool_max_instances", 0)
        )

        private_count = counts["private"]
        public_count = counts["public"]

        if private_count >= private_max:

            if not CONFIG.get(
                "cloud_bursting_enabled",
                False,
            ):

                self.status["decision"] = (
                    "maximum_private_instances_reached"
                )

                return False

            if public_count >= public_max:

                self.status["decision"] = (
                    "maximum_instances_reached"
                )

                return False

        logger.info(
            "Scale OUT | CPU %.2f%% | Private %s/%s | Public %s/%s",
            self.status["cpu_usage"],
            private_count,
            private_max,
            public_count,
            public_max,
        )

        result = await self.scale_out_callback()

        if result is False or result is None:

            raise RuntimeError(
                "Scale out callback did not create an instance"
            )

        self.last_scaling_time = time.monotonic()

        self.status["scale_out_count"] += 1
        self.status["last_action"] = "scale_out"
        self.status["last_action_time"] = time.time()
        self.status["last_error"] = None
        self.status["decision"] = "scaled_out"

        await self.update_instance_status()

        return True

    # =====================================
    # SCALE IN
    # =====================================

    async def perform_scale_in(self, counts=None):

        counts = await self.update_instance_status()

        private_count = counts["private"]
        public_count = counts["public"]

        minimum = int(CONFIG["min_instances"])

        if public_count == 0 and private_count <= minimum:

            self.status["decision"] = (
                "min_instances_reached"
            )

            return False

        logger.info(
            "Scale IN | CPU %.2f%% | Private %s | Public %s",
            self.status["cpu_usage"],
            private_count,
            public_count,
        )

        result = await self.scale_in_callback()

        if result is False or result is None:

            raise RuntimeError(
                "Scale in callback did not remove an instance"
            )

        self.last_scaling_time = time.monotonic()

        self.status["scale_in_count"] += 1
        self.status["last_action"] = "scale_in"
        self.status["last_action_time"] = time.time()
        self.status["last_error"] = None
        self.status["decision"] = "scaled_in"

        await self.update_instance_status()

        return True

    # =====================================
    # EVALUATION
    # =====================================

    async def evaluate(self, cpu_usage):

        now = time.monotonic()

        counts = await self.update_instance_status()

        if cpu_usage is None:

            self.high_load_since = None
            self.low_load_since = None

            self.status["decision"] = (
                "cpu_monitoring_disabled"
            )

            self.status["evaluation_elapsed"] = 0

            return

        cpu_usage = self._validate_cpu(cpu_usage)

        self.status["cpu_usage"] = round(
            cpu_usage,
            2,
        )

        if not self.scaling_enabled():

            self.status["decision"] = "disabled"

            self.high_load_since = None
            self.low_load_since = None

            self.status["evaluation_elapsed"] = 0

            return

        # =====================================
        # COOLDOWN
        # =====================================

        cooldown = max(
            0.0,
            float(CONFIG["cooldown"]),
        )

        remaining = cooldown - (
            now - self.last_scaling_time
        )

        if remaining > 0:

            self.status["decision"] = "cooldown"

            self.status["evaluation_elapsed"] = 0

            self.status["cooldown_remaining"] = round(
                remaining,
                2,
            )

            self.high_load_since = None
            self.low_load_since = None

            return

        self.status["cooldown_remaining"] = 0

        evaluation_period = max(
            0.0,
            float(CONFIG["evaluation_period"]),
        )

        # =====================================
        # SCALE OUT
        # =====================================

        if cpu_usage >= float(
            CONFIG["scale_out_threshold"]
        ):

            self.low_load_since = None

            if self.high_load_since is None:
                self.high_load_since = now

            elapsed = now - self.high_load_since

            self.status["evaluation_elapsed"] = round(
                elapsed,
                2,
            )

            self.status["decision"] = "waiting_scale_out"

            if elapsed < evaluation_period:
                return

            try:

                await self.execute_scaling(
                    action="scale_out",
                    counts=counts,
                )

            finally:

                self.high_load_since = None

            return

        # =====================================
        # SCALE IN
        # =====================================

        if cpu_usage <= float(
            CONFIG["scale_in_threshold"]
        ):

            self.high_load_since = None

            if self.low_load_since is None:
                self.low_load_since = now

            elapsed = now - self.low_load_since

            self.status["evaluation_elapsed"] = round(
                elapsed,
                2,
            )

            self.status["decision"] = "waiting_scale_in"

            if elapsed < evaluation_period:
                return

            try:

                await self.execute_scaling(
                    action="scale_in",
                    counts=counts,
                )

            finally:

                self.low_load_since = None

            return

        # =====================================
        # NORMAL LOAD
        # =====================================

        self.high_load_since = None
        self.low_load_since = None

        self.status["evaluation_elapsed"] = 0
        self.status["decision"] = "normal"

    # =====================================
    # SCALING EXECUTION
    # =====================================

    async def execute_scaling(self, action, counts=None):

        async with self.scaling_lock:

            try:

                if not self.scaling_enabled():
                    return False

                # Recheck cooldown before execution.

                cooldown = max(
                    0.0,
                    float(CONFIG["cooldown"]),
                )

                if (
                    time.monotonic() - self.last_scaling_time
                    < cooldown
                ):

                    self.status["decision"] = "cooldown"
                    return False

                if action == "scale_out":

                    return await self.perform_scale_out(
                        counts
                    )

                if action == "scale_in":

                    return await self.perform_scale_in(
                        counts
                    )

                raise ValueError(
                    f"Unknown scaling action: {action}"
                )

            except Exception as error:

                self.status["last_error"] = str(error)

                self.status["decision"] = (
                    f"{action}_failed"
                )

                logger.exception(
                    "AutoScaler %s operation failed",
                    action,
                )

                return False

    # =====================================
    # MONITOR LOOP
    # =====================================

    async def monitor_loop(self):

        logger.info(
            "AutoScaler monitoring started"
        )

        try:

            if CONFIG.get("enable_cpu_monitoring", True):

                await asyncio.to_thread(
                    psutil.cpu_percent,
                    interval=0.2,
                )

                self._cpu_primed = True

            while self.running:

                try:

                    cpu_usage = await self.get_cpu_usage()

                    await self.evaluate(cpu_usage)

                except asyncio.CancelledError:
                    raise

                except Exception as error:

                    self.status["last_error"] = str(error)

                    self.status["decision"] = (
                        "monitoring_error"
                    )

                    logger.exception(
                        "AutoScaler monitoring error"
                    )

                await asyncio.sleep(
                    max(
                        0.1,
                        float(CONFIG["monitor_interval"]),
                    )
                )

        finally:

            logger.info(
                "AutoScaler monitoring stopped"
            )

    # =====================================
    # START
    # =====================================

    def start(self):

        if self.running:
            return

        if self.task and not self.task.done():
            return

        if not CONFIG.get("enable_scaling", True):

            logger.info(
                "AutoScaler disabled by configuration"
            )

            self.status["enabled"] = False
            self.status["decision"] = "disabled"

            return

        self.running = True
        self.status["enabled"] = True

        self.high_load_since = None
        self.low_load_since = None

        self._cpu_primed = False

        self.task = asyncio.create_task(
            self.monitor_loop()
        )

        logger.info(
            "AutoScaler enabled"
        )

    # =====================================
    # STOP
    # =====================================

    async def stop(self):

        self.running = False
        self.status["enabled"] = False

        if self.task:

            self.task.cancel()

            try:
                await self.task

            except asyncio.CancelledError:
                pass

            self.task = None

        self.high_load_since = None
        self.low_load_since = None

        self.status["evaluation_elapsed"] = 0
        self.status["decision"] = "stopped"

        logger.info(
            "AutoScaler stopped"
        )

    # =====================================
    # STATUS API
    # =====================================

    def get_status(self):

        return {
            **self.status,
            "config": CONFIG.copy(),
        }
