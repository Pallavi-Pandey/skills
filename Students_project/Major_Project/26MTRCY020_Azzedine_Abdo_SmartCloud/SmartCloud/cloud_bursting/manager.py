
import asyncio
import logging
import math
import socket
import time

from datetime import datetime, timezone
from urllib.parse import urlparse

from cloud_bursting.config import (
    BURST_CONFIG,
    validate_burst_config,
)


logger = logging.getLogger("SmartCloud.CloudBursting")


class CloudBurstingManager:

    def __init__(
        self,
        registry,
        docker_manager,
        cost_manager=None,
    ):

        if registry is None:
            raise ValueError("Registry is required")

        if docker_manager is None:
            raise ValueError("Docker manager is required")

        self.registry = registry
        self.docker_manager = docker_manager

        self.config = BURST_CONFIG.copy()
        validate_burst_config(self.config)

        if cost_manager is None:

            from cloud_bursting.cost_manager import CostManager

            cost_manager = CostManager(
                private_instance_cost=self.config[
                    "private_instance_cost"
                ],
                public_instance_cost=self.config[
                    "public_instance_cost"
                ],
                currency=self.config["currency"],
            )

        self.cost_manager = cost_manager

        self.public_instances = {}

        self.next_port = int(
            self.config["public_port_start"]
        )

        self.lock = asyncio.Lock()

    # =====================================
    # TIME NORMALIZATION
    # =====================================

    @staticmethod
    def _normalize_timestamp(value):

        try:

            if isinstance(value, datetime):

                if value.tzinfo is None:
                    value = value.replace(
                        tzinfo=timezone.utc
                    )

                timestamp = value.timestamp()

            elif (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            ):

                timestamp = float(value)

            elif isinstance(value, str):

                parsed = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )

                if parsed.tzinfo is None:
                    parsed = parsed.replace(
                        tzinfo=timezone.utc
                    )

                timestamp = parsed.timestamp()

            else:
                return time.time()

            if not math.isfinite(timestamp):
                return time.time()

            return min(
                timestamp,
                time.time(),
            )

        except (
            ValueError,
            TypeError,
            OverflowError,
            OSError,
        ):

            return time.time()

    # =====================================
    # INSTANCE DISCOVERY
    # =====================================

    async def _get_pool_instances(self):

        servers = await self.registry.get_all_servers()

        private = [
            server for server in servers
            if server.get("pool") == "private"
        ]

        public = [
            server for server in servers
            if server.get("pool") == "public"
        ]

        return private, public

    # =====================================
    # URL PORT EXTRACTION
    # =====================================

    @staticmethod
    def _extract_port(url):

        if not isinstance(url, str) or not url:
            return None

        try:

            parsed = urlparse(url)

            port = parsed.port

            if port is None:
                return None

            if not 1 <= port <= 65535:
                return None

            return port

        except (ValueError, TypeError):
            return None

    # =====================================
    # PORT AVAILABILITY
    # =====================================

    @staticmethod
    def _port_is_available(port):

        try:

            with socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM,
            ) as sock:

                sock.setsockopt(
                    socket.SOL_SOCKET,
                    socket.SO_REUSEADDR,
                    0,
                )

                sock.bind(
                    ("127.0.0.1", int(port))
                )

                return True

        except (OSError, ValueError, TypeError):
            return False

    async def _next_available_port(self):

        servers = await self.registry.get_all_servers()

        used_ports = {
            self._extract_port(server.get("url"))
            for server in servers
        }

        used_ports.discard(None)

        port = max(
            self.next_port,
            int(self.config["public_port_start"]),
        )

        while port <= 65535:

            if (
                port not in used_ports
                and self._port_is_available(port)
            ):

                self.next_port = port + 1

                return port

            port += 1

        raise RuntimeError(
            "No available TCP port for public instances"
        )

    # =====================================
    # DOCKER INSTANCE LOOKUP
    # =====================================

    def _get_docker_instance(self, server_id):

        instances = getattr(
            self.docker_manager,
            "instances",
            {},
        )

        if not isinstance(instances, dict):
            return None

        return instances.get(server_id)

    # =====================================
    # COST RESTORATION
    # =====================================

    def _restore_cost_record(
        self,
        server_id,
        pool,
        created_at,
    ):

        if server_id in self.cost_manager.instances:
            return False

        started_at = self._normalize_timestamp(
            created_at
        )

        restore = getattr(
            self.cost_manager,
            "restore_instance",
            None,
        )

        if callable(restore):

            return restore(
                server_id,
                pool=pool,
                started_at=started_at,
            )

        return self.cost_manager.register_instance(
            server_id,
            pool=pool,
            started_at=started_at,
        )

    # =====================================
    # RESTORE PUBLIC RECORDS
    # =====================================

    async def _restore_public_records(self):

        _, public = await self._get_pool_instances()

        restored_ids = set()

        for server in public:

            server_id = server.get("id")

            if not server_id:
                continue

            container_id = self._get_docker_instance(
                server_id
            )

            if not container_id:
                continue

            created_at = self._normalize_timestamp(
                server.get("created_at")
            )

            port = self._extract_port(
                server.get("url")
            )

            try:

                if server_id not in self.cost_manager.instances:

                    restored = self._restore_cost_record(
                        server_id,
                        "public",
                        created_at,
                    )

                    if not restored:
                        logger.warning(
                            "Could not restore cost record: %s",
                            server_id,
                        )
                        continue

            except Exception:

                logger.exception(
                    "Could not restore cost record for %s",
                    server_id,
                )

                continue

            record = self.public_instances.get(
                server_id
            )

            if record is None:

                record = {
                    "id": server_id,
                    "port": port,
                    "created_at": created_at,
                    "hourly_cost": float(
                        self.config["public_instance_cost"]
                    ),
                    "currency": self.config["currency"],
                    "container_id": container_id,
                }

                self.public_instances[server_id] = record

            else:

                record["port"] = port
                record["container_id"] = container_id

            restored_ids.add(server_id)

        # Remove stale in-memory records.
        for server_id in list(self.public_instances):

            if server_id not in restored_ids:

                self.public_instances.pop(
                    server_id,
                    None,
                )

        return public

    # =====================================
    # POOL STATUS
    # =====================================

    async def get_pool_status(self):

        private, public = await self._get_pool_instances()

        def summarize(instances):

            return {
                "instances": len(instances),
                "healthy": sum(
                    1
                    for server in instances
                    if server.get("healthy", False)
                ),
                "unhealthy": sum(
                    1
                    for server in instances
                    if not server.get("healthy", False)
                ),
                "draining": sum(
                    1
                    for server in instances
                    if server.get("draining", False)
                ),
            }

        private_status = summarize(private)
        public_status = summarize(public)

        private_status["max_instances"] = self.config[
            "private_max_instances"
        ]

        public_status["max_instances"] = self.config[
            "public_max_instances"
        ]

        return {
            "private": private_status,
            "public": public_status,
        }

    # =====================================
    # BURST AVAILABILITY
    # =====================================

    async def can_burst(self):

        if not self.config["enabled"]:
            return False

        private, public = await self._get_pool_instances()

        return (
            len(private) >= self.config["private_max_instances"]
            and len(public) < self.config["public_max_instances"]
        )

    # =====================================
    # SCALE OUT PUBLIC
    # =====================================

    async def scale_out_public(self):

        async with self.lock:

            if not self.config["enabled"]:
                raise RuntimeError(
                    "Cloud bursting is disabled"
                )

            private, public = await self._get_pool_instances()

            if len(private) < self.config["private_max_instances"]:
                raise RuntimeError(
                    "Private pool has not reached maximum capacity"
                )

            if len(public) >= self.config["public_max_instances"]:
                raise RuntimeError(
                    "Public pool maximum capacity reached"
                )

            existing_ids = {
                server["id"]
                for server in public
                if server.get("id")
            }

            existing_ids.update(
                self.public_instances.keys()
            )

            number = 1

            while f"public-server-{number}" in existing_ids:
                number += 1

            server_id = f"public-server-{number}"

            port = await self._next_available_port()

            container_created = False
            cost_registered = False

            try:

                result = await self.docker_manager.create_instance(
                    server_id=server_id,
                    port=port,
                    weight=self.config["instance_weight"],
                    pool="public",
                )

                if not isinstance(result, dict):
                    raise RuntimeError(
                        "Docker returned an invalid creation result"
                    )

                container_id = (
                    result.get("container_id")
                    or self._get_docker_instance(server_id)
                )

                if not container_id:
                    raise RuntimeError(
                        "Docker instance was not registered correctly"
                    )

                container_created = True

                registered_server = await self.registry.get_server(
                    server_id
                )

                if not registered_server:
                    raise RuntimeError(
                        "Created instance is missing from server registry"
                    )

                if registered_server.get("pool") != "public":
                    raise RuntimeError(
                        "Created instance has an incorrect pool"
                    )

                if server_id not in self.cost_manager.instances:

                    registered = self.cost_manager.register_instance(
                        server_id,
                        pool="public",
                    )

                    if not registered:
                        raise RuntimeError(
                            "Public instance cost registration failed"
                        )

                    cost_registered = True

                created_at = self._normalize_timestamp(
                    result.get(
                        "created_at",
                        registered_server.get("created_at"),
                    )
                )

                record = {
                    "id": server_id,
                    "port": port,
                    "created_at": created_at,
                    "hourly_cost": float(
                        self.config["public_instance_cost"]
                    ),
                    "currency": self.config["currency"],
                    "container_id": container_id,
                }

                self.public_instances[server_id] = record

                logger.info(
                    "Public instance created: %s on port %s",
                    server_id,
                    port,
                )

                return {
                    **result,
                    "id": server_id,
                    "pool": "public",
                    "port": port,
                    "hourly_cost": self.config[
                        "public_instance_cost"
                    ],
                    "currency": self.config["currency"],
                }

            except Exception:

                logger.exception(
                    "Failed to create public instance: %s",
                    server_id,
                )

                self.public_instances.pop(
                    server_id,
                    None,
                )

                if container_created:

                    try:

                        await self.docker_manager.remove_instance(
                            server_id
                        )

                    except Exception:

                        logger.exception(
                            "Failed to roll back public instance %s",
                            server_id,
                        )

                if cost_registered:

                    try:

                        self.cost_manager.remove_instance(
                            server_id
                        )

                    except Exception:

                        logger.exception(
                            "Failed to roll back cost record for %s",
                            server_id,
                        )

                raise

    # =====================================
    # WAIT FOR CONNECTIONS
    # =====================================

    async def _wait_for_connections(
        self,
        server_id,
        timeout=30,
    ):

        loop = asyncio.get_running_loop()
        started = loop.time()

        while loop.time() - started < timeout:

            server = await self.registry.get_server(
                server_id
            )

            if server is None:
                return True

            connections = server.get(
                "connections",
                0,
            )

            if (
                isinstance(connections, (int, float))
                and not isinstance(connections, bool)
                and connections <= 0
            ):
                return True

            await asyncio.sleep(0.5)

        return False

    # =====================================
    # SCALE IN PUBLIC
    # =====================================

    async def scale_in_public(self):

        async with self.lock:

            public = await self._restore_public_records()

            candidates = [
                server for server in public
                if (
                    server.get("id") in self.public_instances
                    and not server.get("draining", False)
                )
            ]

            if not candidates:
                raise RuntimeError(
                    "No removable managed public instance available"
                )

            # Prefer unhealthy instances, then oldest instances.
            candidates.sort(
                key=lambda item: (
                    bool(item.get("healthy", False)),
                    self._normalize_timestamp(
                        item.get("created_at")
                    ),
                )
            )

            selected = candidates[0]
            server_id = selected["id"]

            if self._get_docker_instance(server_id) is None:
                raise RuntimeError(
                    f"Public instance is not Docker-managed: {server_id}"
                )

            current = await self.registry.get_server(
                server_id
            )

            if not current:
                raise RuntimeError(
                    f"Public instance disappeared: {server_id}"
                )

            # Stop new requests before waiting for active connections.
            marked = await self.registry.set_draining(
                server_id,
                True,
            )

            if not marked:
                raise RuntimeError(
                    f"Could not drain public instance: {server_id}"
                )

            try:

                drained = await self._wait_for_connections(
                    server_id,
                    timeout=30,
                )

                if not drained:
                    raise RuntimeError(
                        f"Public instance drain timeout: {server_id}"
                    )

                expected_cost = (
                    self.cost_manager.calculate_instance_cost(
                        server_id
                    )
                )

                removed = await self.docker_manager.remove_instance(
                    server_id
                )

                if not removed:
                    raise RuntimeError(
                        f"Failed to remove public instance: {server_id}"
                    )

                transaction = None

                if server_id in self.cost_manager.instances:

                    transaction = self.cost_manager.remove_instance(
                        server_id
                    )

                    if transaction is None:
                        raise RuntimeError(
                            f"Could not finalize cost record: {server_id}"
                        )

                record = self.public_instances.pop(
                    server_id,
                    None,
                )

                cost = expected_cost

                if isinstance(transaction, dict):
                    cost = float(
                        transaction.get(
                            "cost",
                            expected_cost,
                        )
                    )

                currency = (
                    record.get(
                        "currency",
                        self.config["currency"],
                    )
                    if record
                    else self.config["currency"]
                )

                logger.info(
                    "Public instance removed: %s | cost: %.6f %s",
                    server_id,
                    cost,
                    currency,
                )

                return {
                    "id": server_id,
                    "status": "removed",
                    "cost": round(cost, 6),
                    "currency": currency,
                }

            except Exception:

                # If removal did not happen, make the instance
                # available to the load balancer again.
                existing = await self.registry.get_server(
                    server_id
                )

                if existing:

                    try:

                        await self.registry.set_draining(
                            server_id,
                            False,
                        )

                    except Exception:

                        logger.exception(
                            "Could not restore public instance routing: %s",
                            server_id,
                        )

                raise

    # =====================================
    # RUNNING COST
    # =====================================

    async def calculate_running_cost(self):

        await self._restore_public_records()

        return round(
            float(
                self.cost_manager.get_current_cost()
            ),
            6,
        )

    # =====================================
    # COMPLETE STATUS
    # =====================================

    async def get_status(self):

        await self._restore_public_records()

        pools = await self.get_pool_status()

        cost_status = self.cost_manager.get_status()

        instances = []

        for server_id, record in self.public_instances.items():

            instance_cost = (
                self.cost_manager.calculate_instance_cost(
                    server_id
                )
            )

            instances.append({
                "id": server_id,
                "port": record["port"],
                "hourly_cost": record["hourly_cost"],
                "current_cost": round(
                    instance_cost,
                    6,
                ),
                "currency": record["currency"],
                "created_at": record["created_at"],
            })

        total_cost = float(
            cost_status.get("total_cost", 0)
        )

        running_cost = float(
            self.cost_manager.get_current_cost()
        )

        completed_cost = max(
            0,
            total_cost - running_cost,
        )

        return {
            "enabled": self.config["enabled"],
            "pools": pools,
            "public_instances": instances,
            "total_cost": round(total_cost, 6),
            "completed_cost": round(completed_cost, 6),
            "running_cost": round(running_cost, 6),
            "currency": self.config["currency"],
            "cost_breakdown": cost_status.get(
                "breakdown",
                {},
            ),
            "limits": {
                "private_max_instances": self.config[
                    "private_max_instances"
                ],
                "public_max_instances": self.config[
                    "public_max_instances"
                ],
                "total_max_instances": (
                    self.config["private_max_instances"]
                    + self.config["public_max_instances"]
                ),
            },
        }
