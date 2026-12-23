
import asyncio
from datetime import datetime
from urllib.parse import urlparse


class ServerRegistry:

    def __init__(self):
        self.servers = {}
        self.lock = asyncio.Lock()

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_server_id(server_id):

        if (
            not isinstance(server_id, str)
            or not server_id.strip()
        ):
            raise ValueError(
                "server_id must be a non-empty string"
            )

        return server_id.strip()

    @staticmethod
    def _validate_url(url):

        if not isinstance(url, str) or not url.strip():
            raise ValueError(
                "Server URL must be a non-empty string"
            )

        url = url.strip().rstrip("/")

        try:
            parsed = urlparse(url)
            port = parsed.port

        except ValueError:
            raise ValueError("Invalid server URL")

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError(
                "Server URL must be a valid HTTP or HTTPS URL"
            )

        if port is not None and not 1 <= port <= 65535:
            raise ValueError("Invalid server port")

        return url

    @staticmethod
    def _validate_weight(weight):

        if isinstance(weight, bool):
            raise ValueError(
                "Weight must be a positive integer"
            )

        try:
            converted = int(weight)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "Weight must be a positive integer"
            )

        if str(converted) != str(weight).strip():
            raise ValueError(
                "Weight must be an integer"
            )

        if converted < 1:
            raise ValueError(
                "Weight must be at least 1"
            )

        return converted

    @staticmethod
    def _timestamp():
        return datetime.now().astimezone().isoformat()

    # =====================================
    # ADD SERVER
    # =====================================

    async def add_server(
        self,
        server_id,
        url,
        weight=1,
        pool="private",
    ):

        server_id = self._validate_server_id(server_id)
        url = self._validate_url(url)
        weight = self._validate_weight(weight)

        if pool not in ("private", "public"):
            raise ValueError(
                "Pool must be private or public"
            )

        now = self._timestamp()

        async with self.lock:

            if server_id in self.servers:
                return False

            self.servers[server_id] = {
                "id": server_id,
                "url": url,
                "weight": weight,
                "pool": pool,
                "connections": 0,
                "healthy": True,
                "draining": False,
                "created_at": now,
                "updated_at": now,
                "last_health_check": None,
                "health_message": "Waiting for health check",
            }

            return True

    # =====================================
    # REMOVE SERVER SAFELY
    # =====================================

    async def remove_server(self, server_id):

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return False

            if server["connections"] > 0:
                return False

            server["draining"] = True
            server["updated_at"] = self._timestamp()

            self.servers.pop(server_id)

            return True

    # =====================================
    # GET HEALTHY SERVERS
    # =====================================

    async def get_servers(self):

        async with self.lock:

            return [
                server.copy()
                for server in self.servers.values()
                if (
                    server["healthy"]
                    and not server["draining"]
                )
            ]

    # =====================================
    # GET ALL SERVERS
    # =====================================

    async def get_all_servers(self):

        async with self.lock:

            return [
                server.copy()
                for server in self.servers.values()
            ]

    # =====================================
    # GET SERVER
    # =====================================

    async def get_server(self, server_id):

        async with self.lock:

            server = self.servers.get(server_id)

            return server.copy() if server else None

    # =====================================
    # UPDATE HEALTH
    # =====================================

    async def set_health(
        self,
        server_id,
        healthy,
        message=None,
    ):

        if not isinstance(healthy, bool):
            raise ValueError(
                "healthy must be boolean"
            )

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return False

            server["healthy"] = healthy
            server["last_health_check"] = self._timestamp()
            server["updated_at"] = self._timestamp()

            if server["draining"]:
                server["health_message"] = "Draining"

            else:
                server["health_message"] = (
                    str(message)
                    if message is not None
                    else (
                        "Healthy"
                        if healthy
                        else "Unhealthy"
                    )
                )

            return True

    # =====================================
    # DRAINING STATE
    # =====================================

    async def set_draining(
        self,
        server_id,
        draining=True,
    ):

        if not isinstance(draining, bool):
            raise ValueError(
                "draining must be boolean"
            )

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return False

            server["draining"] = draining
            server["updated_at"] = self._timestamp()

            if draining:
                server["health_message"] = "Draining"

            else:
                server["health_message"] = (
                    "Healthy"
                    if server["healthy"]
                    else "Unhealthy"
                )

            return True

    # =====================================
    # BEGIN DRAINING
    # =====================================

    async def begin_draining(self, server_id):

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return None

            if server["draining"]:
                return None

            server["draining"] = True
            server["updated_at"] = self._timestamp()
            server["health_message"] = "Draining"

            return server.copy()

    # =====================================
    # FINALIZE REMOVAL
    # =====================================

    async def finalize_removal(self, server_id):

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return False

            if not server["draining"]:
                return False

            if server["connections"] > 0:
                return False

            self.servers.pop(server_id)

            return True

    # =====================================
    # UPDATE SERVER
    # =====================================

    async def update_server(
        self,
        server_id,
        updates,
    ):

        if not isinstance(updates, dict):
            raise ValueError(
                "updates must be a dictionary"
            )

        allowed_fields = {
            "url",
            "weight",
            "pool",
        }

        if not set(updates).issubset(allowed_fields):
            raise ValueError(
                "Unsupported server update field"
            )

        validated = {}

        if "url" in updates:
            validated["url"] = self._validate_url(
                updates["url"]
            )

        if "weight" in updates:
            validated["weight"] = self._validate_weight(
                updates["weight"]
            )

        if "pool" in updates:

            if updates["pool"] not in (
                "private",
                "public",
            ):
                raise ValueError(
                    "Pool must be private or public"
                )

            validated["pool"] = updates["pool"]

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return False

            if server["connections"] > 0:
                return False

            if server["draining"]:
                return False

            server.update(validated)
            server["updated_at"] = self._timestamp()

            return True

    # =====================================
    # ATOMIC CONNECTION REGISTRATION
    # =====================================

    async def acquire_server(self, server_id):

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return None

            if (
                not server["healthy"]
                or server["draining"]
            ):
                return None

            server["connections"] += 1
            server["updated_at"] = self._timestamp()

            return server.copy()

    # =====================================
    # CONNECTION MANAGEMENT
    # =====================================

    async def increment_connections(self, server_id):

        result = await self.acquire_server(server_id)

        return result is not None

    async def decrement_connections(self, server_id):

        async with self.lock:

            server = self.servers.get(server_id)

            if server is None:
                return False

            server["connections"] = max(
                0,
                server["connections"] - 1,
            )

            server["updated_at"] = self._timestamp()

            return True

    # =====================================
    # SERVER COUNTS
    # =====================================

    async def count_servers(self):

        async with self.lock:
            return len(self.servers)

    async def count_healthy_servers(self):

        async with self.lock:

            return sum(
                1
                for server in self.servers.values()
                if (
                    server["healthy"]
                    and not server["draining"]
                )
            )

    async def count_pool_servers(self, pool):

        if pool not in ("private", "public"):
            raise ValueError(
                "Pool must be private or public"
            )

        async with self.lock:

            return sum(
                1
                for server in self.servers.values()
                if server["pool"] == pool
            )

    async def count_connections(self):

        async with self.lock:

            return sum(
                server["connections"]
                for server in self.servers.values()
            )
