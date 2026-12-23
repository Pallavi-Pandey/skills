
import asyncio
import logging
import socket
from urllib.parse import urlparse

from monitoring.health_monitor import HealthMonitor
from monitoring.analytics import AnalyticsEngine
from monitoring.graph_generator import GraphGenerator
from monitoring.report_generator import ReportGenerator
from monitoring.alert_manager import AlertManager
from monitoring.metrics_collector import MetricsCollector
from monitoring.notification_manager import NotificationManager
from monitoring.performance_monitor import PerformanceMonitor
from monitoring.snapshot_collector import SnapshotCollector
from monitoring.system_monitor import SystemMonitor
from monitoring.log_manager import LogManager

from load_testing.generator import LoadTestGenerator

from cloud_bursting.cost_manager import CostManager
from cloud_bursting.budget_manager import BudgetManager
from cloud_bursting.cost_report import CostReport
from cloud_bursting.manager import CloudBurstingManager
from cloud_bursting.config import BURST_CONFIG

from autoscaler.engine import AutoScaler
from autoscaler.docker_manager import DockerInstanceManager
from autoscaler.config import CONFIG

from rolling_update.manager import RollingUpdateManager
from config.settings_manager import SettingsManager


logger = logging.getLogger("SmartCloud.Services")


class SmartCloudServices:

    def __init__(self, registry):

        self.registry = registry
        self.settings = SettingsManager()

        self.docker_manager = DockerInstanceManager(registry)

        self._private_counter = 0
        self._private_port = 8200
        self._rolling_port = 8300

        self._scaling_lock = asyncio.Lock()
        self._port_lock = asyncio.Lock()
        self._initialize_lock = asyncio.Lock()
        self._close_lock = asyncio.Lock()
        self._monitoring_lock = asyncio.Lock()
        self._budget_lock = asyncio.Lock()

        self._reserved_ports = set()
        self._services = {}

        self.monitoring_started = False
        self.initialized = False
        self.closed = False

        if int(CONFIG["max_instances"]) != int(
            BURST_CONFIG["private_max_instances"]
        ):
            raise ValueError(
                "Autoscaler max_instances must match "
                "Cloud Bursting private_max_instances"
            )

        if int(CONFIG["public_pool_max_instances"]) != int(
            BURST_CONFIG["public_max_instances"]
        ):
            raise ValueError(
                "Autoscaler public_pool_max_instances must match "
                "Cloud Bursting public_max_instances"
            )

        # Logging

        self.log_manager = LogManager()
        self.log_manager.configure_root_logger()

        # Monitoring

        self.analytics = AnalyticsEngine()
        self.metrics_collector = MetricsCollector()
        self.alert_manager = AlertManager()
        self.notification_manager = NotificationManager()
        self.system_monitor = SystemMonitor()

        self.performance_monitor = PerformanceMonitor(
            registry=registry,
            analytics=None,
            interval=5,
        )

        self.snapshot_collector = SnapshotCollector(
            registry=registry,
            analytics=self.analytics,
            interval=5,
            metrics_provider=self._provide_snapshot_metrics,
        )

        self.health_monitor = HealthMonitor(registry)

        # Cost and budget

        settings_data = self.settings.get()

        cost_settings = settings_data.get(
            "cost_management",
            {},
        )

        self.cost_manager = CostManager(
            private_instance_cost=CONFIG.get(
                "private_instance_cost",
                BURST_CONFIG["private_instance_cost"],
            ),
            public_instance_cost=BURST_CONFIG[
                "public_instance_cost"
            ],
            currency=cost_settings.get(
                "currency",
                BURST_CONFIG["currency"],
            ),
        )

        self.budget_manager = BudgetManager(
            monthly_budget=cost_settings.get(
                "monthly_budget",
                100.0,
            ),
            warning_threshold=cost_settings.get(
                "warning_threshold",
                80.0,
            ),
            currency=cost_settings.get(
                "currency",
                BURST_CONFIG["currency"],
            ),
        )

        self.cost_report = CostReport()

        # Load testing

        self.load_generator = LoadTestGenerator()

        # Cloud bursting

        self.cloud_bursting = CloudBurstingManager(
            registry=registry,
            docker_manager=self.docker_manager,
            cost_manager=self.cost_manager,
        )

        # Auto scaler

        self.autoscaler = AutoScaler(
            registry=registry,
            scale_out_callback=self.scale_out_private,
            scale_in_callback=self.scale_in_private,
        )

        # Rolling updates

        self.rolling_manager = RollingUpdateManager(
            registry,
            self.create_replacement,
            self.remove_instance,
            docker_manager=self.docker_manager,
        )

        # Service registry

        self._services.update({
            "registry": self.registry,
            "settings_manager": self.settings,
            "health_monitor": self.health_monitor,
            "analytics": self.analytics,
            "graph_generator": GraphGenerator(),
            "report_generator": ReportGenerator(),
            "metrics_collector": self.metrics_collector,
            "alert_manager": self.alert_manager,
            "notification_manager": self.notification_manager,
            "system_monitor": self.system_monitor,
            "performance_monitor": self.performance_monitor,
            "snapshot_collector": self.snapshot_collector,
            "log_manager": self.log_manager,
            "load_generator": self.load_generator,
            "cost_manager": self.cost_manager,
            "budget_manager": self.budget_manager,
            "cost_report": self.cost_report,
            "docker_manager": self.docker_manager,
            "cloud_bursting": self.cloud_bursting,
            "bursting_manager": self.cloud_bursting,
            "autoscaler": self.autoscaler,
            "rolling_manager": self.rolling_manager,
            "service_manager": self,
        })

    # =====================================
    # METRICS
    # =====================================

    async def _provide_snapshot_metrics(self):

        summary = await self.metrics_collector.get_summary()
        cost_data = self.cost_manager.get_status()

        return {
            "total_requests": summary.get("total_requests", 0),
            "errors": summary.get("failed_requests", 0),
            "average_latency_ms": summary.get(
                "average_latency_ms", 0
            ),
            "request_rate": summary.get("request_rate", 0),
            "total_cost": cost_data.get("total_cost", 0),
        }

    # =====================================
    # COST MANAGEMENT
    # =====================================

    def _register_instance_cost(
        self,
        instance_id,
        pool,
        started_at=None,
    ):

        if instance_id in self.cost_manager.instances:
            return False

        return self.cost_manager.register_instance(
            instance_id,
            pool=pool,
            started_at=started_at,
        )

    def _remove_instance_cost(self, instance_id):

        if instance_id not in self.cost_manager.instances:
            return False

        return self.cost_manager.remove_instance(instance_id)

    async def sync_budget_spending(self):

        async with self._budget_lock:

            cost_status = self.cost_manager.get_status()

            amount = float(
                cost_status.get("total_cost", 0.0)
            )

            return self.budget_manager.update_spending(amount)

    # =====================================
    # INITIALIZATION
    # =====================================

    async def initialize(self):

        async with self._initialize_lock:

            if self.initialized:
                return True

            if self.closed:
                raise RuntimeError(
                    "SmartCloud services have already been closed"
                )

            await self.docker_manager.initialize()

            managed_instances = (
                await self.docker_manager.list_instances()
            )

            restored = 0

            for instance in managed_instances:

                if instance.get("status") != "running":
                    continue

                instance_id = instance["id"]
                pool = instance.get("pool", "private")

                created_at = instance.get("created_at")

                if self._register_instance_cost(
                    instance_id,
                    pool,
                    started_at=created_at,
                ):
                    restored += 1

                if instance_id.startswith("private-server-"):

                    try:
                        number = int(
                            instance_id.rsplit("-", 1)[1]
                        )

                        self._private_counter = max(
                            self._private_counter,
                            number,
                        )

                    except (IndexError, ValueError):
                        logger.warning(
                            "Could not restore instance counter: %s",
                            instance_id,
                        )

            await self.sync_budget_spending()

            self.initialized = True

            logger.info(
                "SmartCloud initialized: %s instances, %s cost records restored",
                len(managed_instances),
                restored,
            )

            return True

    # =====================================
    # START MONITORING
    # =====================================

    async def start_monitoring(self):

        async with self._monitoring_lock:

            if self.monitoring_started:
                return True

            if self.closed:
                raise RuntimeError(
                    "Cannot start monitoring after shutdown"
                )

            if not self.initialized:
                await self.initialize()

            started = []

            try:

                await self.health_monitor.start()
                started.append(self.health_monitor)

                await self.performance_monitor.start()
                started.append(self.performance_monitor)

                await self.snapshot_collector.start()
                started.append(self.snapshot_collector)

                self.monitoring_started = True

                logger.info("Monitoring started")

                return True

            except Exception:

                logger.exception(
                    "Failed to start monitoring"
                )

                for service in reversed(started):

                    try:
                        await service.stop()
                    except Exception:
                        logger.exception(
                            "Monitoring rollback failed"
                        )

                self.monitoring_started = False
                raise

    # =====================================
    # STOP MONITORING
    # =====================================

    async def stop_monitoring(self):

        async with self._monitoring_lock:

            services = [
                self.snapshot_collector,
                self.performance_monitor,
                self.health_monitor,
            ]

            for service in services:

                try:
                    await service.stop()
                except Exception:
                    logger.exception(
                        "Monitoring service shutdown failed"
                    )

            self.monitoring_started = False

    # =====================================
    # SHUTDOWN
    # =====================================

    async def close(self):

        async with self._close_lock:

            if self.closed:
                return

            logger.info("Closing SmartCloud services")

            try:
                await self.autoscaler.stop()
            except Exception:
                logger.exception("AutoScaler shutdown failed")

            try:

                if self.load_generator.running:

                    await self.load_generator.stop_test()

                    run_task = getattr(
                        self.load_generator,
                        "_run_task",
                        None,
                    )

                    if (
                        run_task
                        and run_task is not asyncio.current_task()
                    ):

                        try:
                            await asyncio.wait_for(
                                asyncio.shield(run_task),
                                timeout=15,
                            )

                        except asyncio.TimeoutError:

                            run_task.cancel()

                            await asyncio.gather(
                                run_task,
                                return_exceptions=True,
                            )

            except Exception:
                logger.exception(
                    "Load generator shutdown failed"
                )

            await self.stop_monitoring()

            try:
                await self.docker_manager.close()
            except Exception:
                logger.exception(
                    "Docker manager shutdown failed"
                )

            try:
                self.log_manager.close()
            except Exception:
                logger.exception(
                    "Log manager shutdown failed"
                )

            self.initialized = False
            self.closed = True

            logger.info("SmartCloud services closed")

    # =====================================
    # PORT MANAGEMENT
    # =====================================

    @staticmethod
    def _port_is_available(port):

        try:

            with socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM,
            ) as sock:

                sock.bind(("0.0.0.0", int(port)))
                return True

        except OSError:
            return False

    async def _next_port(self, start_port):

        async with self._port_lock:

            servers = await self.registry.get_all_servers()

            used_ports = set()

            for server in servers:

                try:
                    parsed = urlparse(server.get("url", ""))

                    if parsed.port:
                        used_ports.add(parsed.port)

                except ValueError:
                    continue

            port = int(start_port)

            while port <= 65535:

                if (
                    port not in used_ports
                    and port not in self._reserved_ports
                    and self._port_is_available(port)
                ):

                    self._reserved_ports.add(port)
                    return port

                port += 1

            raise RuntimeError("No available TCP ports")

    async def _release_port(self, port):

        async with self._port_lock:
            self._reserved_ports.discard(port)

    # =====================================
    # PRIVATE SCALE OUT
    # =====================================

    async def scale_out_private(self):

        if self.closed:
            raise RuntimeError("Services are closed")

        async with self._scaling_lock:

            servers = await self.registry.get_all_servers()

            private_instances = [
                item for item in servers
                if item.get("pool") == "private"
            ]

            if len(private_instances) >= int(
                CONFIG["max_instances"]
            ):

                if not CONFIG.get(
                    "cloud_bursting_enabled",
                    False,
                ):
                    raise RuntimeError(
                        "Private instance limit reached"
                    )

                result = await self.cloud_bursting.scale_out_public()

                await self.sync_budget_spending()

                if not result:
                    raise RuntimeError(
                        "Unable to create public instance"
                    )

                return result

            existing_ids = {
                item["id"] for item in servers
            }

            while True:

                self._private_counter += 1

                server_id = (
                    f"private-server-{self._private_counter}"
                )

                if server_id not in existing_ids:
                    break

            port = await self._next_port(self._private_port)
            self._private_port = port + 1

            try:

                result = await self.docker_manager.create_instance(
                    server_id=server_id,
                    port=port,
                    weight=1,
                    pool="private",
                )

                registered = self._register_instance_cost(
                    server_id,
                    "private",
                )

                if not registered:
                    raise RuntimeError(
                        f"Cost registration failed: {server_id}"
                    )

                await self.sync_budget_spending()

                logger.info(
                    "Private instance created: %s",
                    server_id,
                )

                return result

            except Exception:

                logger.exception(
                    "Private scale out failed: %s",
                    server_id,
                )

                try:
                    if server_id in self.docker_manager.instances:
                        await self.docker_manager.remove_instance(
                            server_id
                        )
                except Exception:
                    logger.exception(
                        "Private instance rollback failed"
                    )

                self._remove_instance_cost(server_id)
                await self.sync_budget_spending()

                raise

            finally:
                await self._release_port(port)

    # =====================================
    # PRIVATE SCALE IN
    # =====================================

    async def scale_in_private(self):

        if self.closed:
            raise RuntimeError("Services are closed")

        async with self._scaling_lock:

            servers = await self.registry.get_all_servers()

            private_instances = [
                item for item in servers
                if item.get("pool") == "private"
            ]

            public_instances = [
                item for item in servers
                if item.get("pool") == "public"
            ]

            minimum = int(CONFIG["min_instances"])

            if public_instances:

                result = await self.cloud_bursting.scale_in_public()

                await self.sync_budget_spending()

                if result:
                    return result

            if len(private_instances) <= minimum:
                raise RuntimeError(
                    "Minimum private capacity reached"
                )

            candidates = []

            for server_id in list(
                self.docker_manager.instances.keys()
            ):

                server = await self.registry.get_server(server_id)

                if (
                    server
                    and server.get("pool") == "private"
                    and server.get("healthy", False)
                    and not server.get("draining", False)
                    and server.get("connections", 0) == 0
                ):
                    candidates.append(server)

            if not candidates:
                raise RuntimeError(
                    "No idle healthy private instance available"
                )

            candidates.sort(
                key=lambda item: item.get("created_at", ""),
                reverse=True,
            )

            selected = candidates[0]
            server_id = selected["id"]

            await self.registry.set_draining(server_id, True)

            current = await self.registry.get_server(server_id)

            if (
                current is None
                or current.get("connections", 0) > 0
            ):

                if current:
                    await self.registry.set_draining(
                        server_id,
                        False,
                    )

                raise RuntimeError(
                    f"Instance became busy: {server_id}"
                )

            try:

                removed = await self.docker_manager.remove_instance(
                    server_id
                )

                if not removed:
                    raise RuntimeError(
                        f"Failed to remove {server_id}"
                    )

                self._remove_instance_cost(server_id)
                await self.sync_budget_spending()

                return True

            except Exception:

                current = await self.registry.get_server(server_id)

                if current:
                    await self.registry.set_draining(
                        server_id,
                        False,
                    )

                raise

    # =====================================
    # ROLLING UPDATE REPLACEMENT
    # =====================================

    async def create_replacement(
        self,
        old_server,
        replacement_id,
        new_version,
    ):

        old_server_id = old_server.get("id")

        if not old_server_id:
            raise ValueError("Original server ID is missing")

        if old_server_id not in self.docker_manager.instances:
            raise RuntimeError(
                f"Unmanaged instance: {old_server_id}"
            )

        port = await self._next_port(self._rolling_port)
        self._rolling_port = port + 1

        pool = old_server.get("pool", "private")

        try:

            result = await self.docker_manager.create_instance(
                server_id=replacement_id,
                port=port,
                weight=old_server.get("weight", 1),
                pool=pool,
                app_version=new_version,
            )

            registered = self._register_instance_cost(
                replacement_id,
                pool,
            )

            if not registered:
                raise RuntimeError(
                    f"Cost registration failed: {replacement_id}"
                )

            await self.sync_budget_spending()

            logger.info(
                "Replacement created: %s",
                replacement_id,
            )

            return result

        except Exception:

            logger.exception(
                "Replacement creation failed: %s",
                replacement_id,
            )

            try:
                if replacement_id in self.docker_manager.instances:
                    await self.docker_manager.remove_instance(
                        replacement_id
                    )
            except Exception:
                logger.exception(
                    "Replacement rollback failed"
                )

            self._remove_instance_cost(replacement_id)
            await self.sync_budget_spending()

            raise

        finally:
            await self._release_port(port)

    # =====================================
    # REMOVE INSTANCE
    # =====================================

    async def remove_instance(self, server_id):

        server = await self.registry.get_server(server_id)

        if server:

            await self.registry.set_draining(server_id, True)

            server = await self.registry.get_server(server_id)

            if (
                server
                and server.get("connections", 0) > 0
            ):

                await self.registry.set_draining(
                    server_id,
                    False,
                )

                return False

        try:

            removed = await self.docker_manager.remove_instance(
                server_id
            )

            if removed:
                self._remove_instance_cost(server_id)
                await self.sync_budget_spending()

            return removed

        except Exception:

            current = await self.registry.get_server(server_id)

            if current:
                await self.registry.set_draining(
                    server_id,
                    False,
                )

            logger.exception(
                "Instance removal failed: %s",
                server_id,
            )

            raise

    # =====================================
    # SERVICE ACCESS
    # =====================================

    def get_all(self):
        return self._services


def create_services(registry):

    manager = SmartCloudServices(registry)

    return manager.get_all()
