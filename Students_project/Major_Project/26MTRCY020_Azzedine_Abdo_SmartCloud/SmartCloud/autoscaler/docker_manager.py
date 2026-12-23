
import asyncio
import logging
import math
import time

from datetime import datetime

import aiohttp
import docker

from docker.errors import DockerException, NotFound


logger = logging.getLogger("SmartCloud.DockerManager")


class DockerInstanceManager:

    def __init__(
        self,
        registry,
        image="smartcloud-backend:latest",
        network="smartcloud-network",
    ):

        self.registry = registry
        self.image = image
        self.network = network

        self.client = docker.from_env()

        self.lock = asyncio.Lock()
        self.initialize_lock = asyncio.Lock()

        # server_id -> Docker container ID
        self.instances = {}

        self.initialized = False
        self.closed = False

    # =====================================
    # VALIDATION HELPERS
    # =====================================

    @staticmethod
    def _get_weight(value):

        try:
            if isinstance(value, bool):
                return 1

            weight = int(value)

            return max(1, min(weight, 10000))

        except (TypeError, ValueError, OverflowError):
            return 1

    @staticmethod
    def _get_pool(value):

        return (
            value
            if value in ("private", "public")
            else "private"
        )

    # =====================================
    # INITIALIZATION
    # =====================================

    async def initialize(self):

        async with self.initialize_lock:

            if self.closed:
                raise RuntimeError(
                    "Docker manager is closed"
                )

            if self.initialized:
                return True

            try:

                await asyncio.to_thread(
                    self.client.ping
                )

                await asyncio.to_thread(
                    self.client.networks.get,
                    self.network,
                )

                await asyncio.to_thread(
                    self.client.images.get,
                    self.image,
                )

                await self._restore_existing_instances()

                self.initialized = True

                logger.info(
                    "Docker initialized successfully. Managed instances: %s",
                    len(self.instances),
                )

                return True

            except NotFound as exc:

                raise RuntimeError(
                    "Required Docker network or image was not found. "
                    f"Network: {self.network}, Image: {self.image}"
                ) from exc

            except DockerException as exc:

                logger.exception(
                    "Docker initialization failed"
                )

                raise RuntimeError(
                    f"Could not initialize Docker: {exc}"
                ) from exc

    # =====================================
    # RESTORE EXISTING CONTAINERS
    # =====================================

    async def _restore_existing_instances(self):

        containers = await asyncio.to_thread(
            self.client.containers.list,
            all=True,
            filters={
                "label": "managed_by=smartcloud"
            },
        )

        restored = {}

        for container in containers:

            try:

                await asyncio.to_thread(
                    container.reload
                )

                server_id = container.name

                existing = await self.registry.get_server(
                    server_id
                )

                if container.status != "running":

                    if existing:

                        await self.registry.set_health(
                            server_id,
                            False,
                            "Managed Docker container is not running",
                        )

                    logger.warning(
                        "Managed container is not running: %s",
                        server_id,
                    )

                    continue

                port = self._get_host_port(container)

                if not port:

                    logger.warning(
                        "Could not find host port for %s",
                        server_id,
                    )

                    if existing:
                        await self.registry.set_health(
                            server_id,
                            False,
                            "Docker host port could not be determined",
                        )

                    continue

                pool = self._get_pool(
                    container.labels.get(
                        "pool",
                        "private",
                    )
                )

                weight = self._get_weight(
                    container.labels.get(
                        "weight",
                        "1",
                    )
                )

                url = f"http://127.0.0.1:{port}"

                healthy = await self.wait_until_healthy(
                    url,
                    retries=5,
                    interval=1,
                )

                if not healthy:

                    if existing:

                        await self.registry.set_health(
                            server_id,
                            False,
                            "Restored container failed health check",
                        )

                    logger.warning(
                        "Restored container failed health check: %s",
                        server_id,
                    )

                    continue

                if not existing:

                    added = await self.registry.add_server(
                        server_id=server_id,
                        url=url,
                        weight=weight,
                        pool=pool,
                    )

                    if not added:

                        logger.warning(
                            "Could not restore registry entry: %s",
                            server_id,
                        )

                        continue

                else:

                    # Synchronize registry metadata with Docker.
                    await self.registry.update_server(
                        server_id,
                        {
                            "url": url,
                            "weight": weight,
                            "pool": pool,
                        },
                    )

                    await self.registry.set_draining(
                        server_id,
                        False,
                    )

                    await self.registry.set_health(
                        server_id,
                        True,
                        "Restored container is healthy",
                    )

                restored[server_id] = container.id

                logger.info(
                    "Restored container: %s | pool=%s | port=%s",
                    server_id,
                    pool,
                    port,
                )

            except Exception:

                logger.exception(
                    "Failed to restore container: %s",
                    getattr(container, "name", "unknown"),
                )

        async with self.lock:
            self.instances.update(restored)

    # =====================================
    # EXTRACT HOST PORT
    # =====================================

    @staticmethod
    def _get_host_port(container):

        try:

            ports = (
                container.attrs
                .get("NetworkSettings", {})
                .get("Ports", {})
            )

            bindings = ports.get("8001/tcp")

            if not bindings:
                return None

            for binding in bindings:

                if not binding:
                    continue

                host_port = binding.get("HostPort")

                if host_port:

                    port = int(host_port)

                    if 1 <= port <= 65535:
                        return port

            return None

        except (
            AttributeError,
            IndexError,
            KeyError,
            TypeError,
            ValueError,
        ):

            return None

    # =====================================
    # EXTRACT CREATION TIME
    # =====================================

    @staticmethod
    def _get_created_at(container):

        value = container.labels.get(
            "created_at"
        )

        if value:

            try:

                timestamp = float(value)

                if math.isfinite(timestamp):
                    return timestamp

            except (TypeError, ValueError, OverflowError):
                pass

        try:

            created = container.attrs.get(
                "Created"
            )

            if created:

                return datetime.fromisoformat(
                    created.replace("Z", "+00:00")
                ).timestamp()

        except (
            ValueError,
            TypeError,
            OverflowError,
        ):
            pass

        return time.time()

    # =====================================
    # HEALTH CHECK
    # =====================================

    async def wait_until_healthy(
        self,
        url,
        retries=15,
        interval=1,
    ):

        retries = max(1, int(retries))
        interval = max(0.1, float(interval))

        timeout = aiohttp.ClientTimeout(
            total=2
        )

        async with aiohttp.ClientSession(
            timeout=timeout
        ) as session:

            for attempt in range(retries):

                try:

                    async with session.get(
                        f"{url.rstrip('/')}/health"
                    ) as response:

                        if response.status == 200:

                            data = await response.json()

                            if data.get("status") == "healthy":
                                return True

                except (
                    asyncio.TimeoutError,
                    aiohttp.ClientError,
                    ValueError,
                ):

                    pass

                if attempt + 1 < retries:
                    await asyncio.sleep(interval)

        return False

    # =====================================
    # CREATE INSTANCE
    # =====================================

    async def create_instance(
        self,
        server_id,
        port,
        weight=1,
        pool="private",
        app_version="v1",
    ):

        if self.closed:
            raise RuntimeError(
                "Docker manager is closed"
            )

        if not self.initialized:
            raise RuntimeError(
                "Docker manager is not initialized"
            )

        if (
            not isinstance(server_id, str)
            or not server_id.strip()
        ):
            raise ValueError(
                "Invalid server ID"
            )

        server_id = server_id.strip()

        if pool not in ("private", "public"):
            raise ValueError(
                "Pool must be private or public"
            )

        if isinstance(port, bool) or isinstance(weight, bool):
            raise ValueError(
                "Port and weight must be integers"
            )

        try:

            port = int(port)
            weight = int(weight)

        except (
            TypeError,
            ValueError,
            OverflowError,
        ):

            raise ValueError(
                "Port and weight must be integers"
            )

        if not 1 <= port <= 65535:
            raise ValueError(
                "Port must be between 1 and 65535"
            )

        if not 1 <= weight <= 10000:
            raise ValueError(
                "Weight must be between 1 and 10000"
            )

        if (
            not isinstance(app_version, str)
            or not app_version.strip()
        ):
            raise ValueError(
                "Application version is required"
            )

        app_version = app_version.strip()

        async with self.lock:

            existing = await self.registry.get_server(
                server_id
            )

            if existing or server_id in self.instances:
                raise ValueError(
                    f"Instance already exists: {server_id}"
                )

            container = None
            registered = False

            created_at = time.time()

            try:

                container = await asyncio.to_thread(
                    self.client.containers.run,

                    self.image,

                    detach=True,

                    name=server_id,

                    ports={
                        "8001/tcp": (
                            "127.0.0.1",
                            port,
                        )
                    },

                    environment={
                        "INSTANCE_ID": server_id,
                        "APP_VERSION": app_version,
                    },

                    network=self.network,

                    restart_policy={
                        "Name": "unless-stopped"
                    },

                    labels={
                        "managed_by": "smartcloud",
                        "pool": pool,
                        "weight": str(weight),
                        "app_version": app_version,
                        "created_at": str(created_at),
                    },
                )

                url = f"http://127.0.0.1:{port}"

                healthy = await self.wait_until_healthy(
                    url,
                    retries=20,
                    interval=1,
                )

                if not healthy:

                    raise RuntimeError(
                        f"Instance failed health check: {server_id}"
                    )

                added = await self.registry.add_server(
                    server_id=server_id,
                    url=url,
                    weight=weight,
                    pool=pool,
                )

                if not added:

                    raise RuntimeError(
                        f"Failed to register instance: {server_id}"
                    )

                registered = True

                self.instances[server_id] = container.id

                logger.info(
                    "Instance created: %s | port=%s | pool=%s | version=%s",
                    server_id,
                    port,
                    pool,
                    app_version,
                )

                return {
                    "id": server_id,
                    "url": url,
                    "container_id": container.id,
                    "pool": pool,
                    "version": app_version,
                    "weight": weight,
                    "created_at": created_at,
                    "status": "running",
                }

            except BaseException:

                if registered:

                    try:

                        await self.registry.remove_server(
                            server_id
                        )

                    except Exception:

                        logger.exception(
                            "Failed to roll back registry entry: %s",
                            server_id,
                        )

                self.instances.pop(
                    server_id,
                    None,
                )

                if container:

                    try:

                        await asyncio.to_thread(
                            container.remove,
                            force=True,
                        )

                    except DockerException:

                        logger.exception(
                            "Failed to clean up container: %s",
                            server_id,
                        )

                raise

    # =====================================
    # LIST MANAGED INSTANCES
    # =====================================

    async def list_instances(self):

        if self.closed:
            return []

        containers = await asyncio.to_thread(
            self.client.containers.list,
            all=True,
            filters={
                "label": "managed_by=smartcloud"
            },
        )

        result = []
        discovered = {}

        for container in containers:

            try:

                await asyncio.to_thread(
                    container.reload
                )

                server_id = container.name

                discovered[server_id] = container.id

                result.append({
                    "id": server_id,
                    "container_id": container.id,
                    "status": container.status,
                    "labels": dict(container.labels),

                    "pool": self._get_pool(
                        container.labels.get(
                            "pool",
                            "private",
                        )
                    ),

                    "version": container.labels.get(
                        "app_version",
                        "unknown",
                    ),

                    "weight": self._get_weight(
                        container.labels.get(
                            "weight",
                            "1",
                        )
                    ),

                    "created_at": self._get_created_at(
                        container
                    ),
                })

            except Exception:

                logger.exception(
                    "Failed to inspect container: %s",
                    getattr(container, "name", "unknown"),
                )

        async with self.lock:
            self.instances = discovered

        return result

    # =====================================
    # GET INSTANCE
    # =====================================

    async def get_instance(self, server_id):

        if self.closed:
            return None

        container_id = self.instances.get(
            server_id
        )

        if not container_id:
            return None

        try:

            container = await asyncio.to_thread(
                self.client.containers.get,
                container_id,
            )

            await asyncio.to_thread(
                container.reload
            )

            return {
                "id": server_id,
                "container_id": container.id,
                "status": container.status,
                "labels": dict(container.labels),

                "pool": self._get_pool(
                    container.labels.get(
                        "pool",
                        "private",
                    )
                ),

                "version": container.labels.get(
                    "app_version",
                    "unknown",
                ),

                "weight": self._get_weight(
                    container.labels.get(
                        "weight",
                        "1",
                    )
                ),

                "created_at": self._get_created_at(
                    container
                ),
            }

        except NotFound:

            async with self.lock:
                self.instances.pop(
                    server_id,
                    None,
                )

            return None

        except DockerException:

            logger.exception(
                "Failed to inspect instance: %s",
                server_id,
            )

            return None

    # =====================================
    # REMOVE INSTANCE
    # =====================================

    async def remove_instance(self, server_id):

        if self.closed:
            raise RuntimeError(
                "Docker manager is closed"
            )

        if (
            not isinstance(server_id, str)
            or not server_id.strip()
        ):
            raise ValueError(
                "Invalid server ID"
            )

        server_id = server_id.strip()

        async with self.lock:

            container_id = self.instances.get(
                server_id
            )

            if not container_id:

                containers = await asyncio.to_thread(
                    self.client.containers.list,
                    all=True,
                    filters={
                        "label": "managed_by=smartcloud"
                    },
                )

                for item in containers:

                    if item.name == server_id:
                        container_id = item.id
                        break

            if not container_id:

                # Clean a stale registry record if the
                # Docker container has already disappeared.
                existing = await self.registry.get_server(
                    server_id
                )

                if existing:

                    await self.registry.remove_server(
                        server_id
                    )

                    logger.warning(
                        "Removed stale registry entry: %s",
                        server_id,
                    )

                    return True

                return False

            try:

                container = await asyncio.to_thread(
                    self.client.containers.get,
                    container_id,
                )

                await asyncio.to_thread(
                    container.remove,
                    force=True,
                )

            except NotFound:

                logger.warning(
                    "Container already removed: %s",
                    server_id,
                )

            except DockerException:

                logger.exception(
                    "Failed to remove container: %s",
                    server_id,
                )

                raise

            self.instances.pop(
                server_id,
                None,
            )

            await self.registry.remove_server(
                server_id
            )

            logger.info(
                "Instance removed: %s",
                server_id,
            )

            return True

    # =====================================
    # SHUTDOWN
    # =====================================

    async def close(self):

        if self.closed:
            return

        async with self.lock:

            if self.closed:
                return

            try:

                if self.client:

                    await asyncio.to_thread(
                        self.client.close
                    )

            except DockerException:

                logger.exception(
                    "Failed to close Docker client"
                )

            finally:

                self.initialized = False
                self.closed = True

        logger.info(
            "Docker manager closed. Running containers were preserved."
        )
