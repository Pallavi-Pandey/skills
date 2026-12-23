
import asyncio
import inspect
import logging

from datetime import datetime, timezone

from rolling_update.config import (
    ROLLING_UPDATE_CONFIG,
    validate_rolling_update_config,
)


logger = logging.getLogger("SmartCloud.RollingUpdate")


class RollingUpdateManager:

    def __init__(
        self,
        registry,
        create_replacement_callback,
        remove_instance_callback,
        docker_manager=None,
    ):

        if registry is None:
            raise ValueError("Registry is required")

        if not callable(create_replacement_callback):
            raise ValueError("Create replacement callback must be callable")

        if not callable(remove_instance_callback):
            raise ValueError("Remove instance callback must be callable")

        self.registry = registry

        self.create_replacement = create_replacement_callback
        self.remove_instance = remove_instance_callback

        self.docker_manager = (
            docker_manager
            or getattr(
                getattr(create_replacement_callback, "__self__", None),
                "docker_manager",
                None,
            )
        )

        self.config = dict(ROLLING_UPDATE_CONFIG)
        validate_rolling_update_config(self.config)

        self.running = False
        self.history = []
        self.current_update = None

        self.lock = asyncio.Lock()
        self.draining_instances = set()

    # =====================================
    # HELPERS
    # =====================================

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _valid_version(version):

        return (
            isinstance(version, str)
            and bool(version.strip())
            and len(version.strip()) <= 64
        )

    @staticmethod
    def _valid_server_id(server_id):

        return (
            isinstance(server_id, str)
            and bool(server_id.strip())
            and len(server_id.strip()) <= 128
        )

    @staticmethod
    async def _resolve(value):

        if inspect.isawaitable(value):
            return await value

        return value

    def _record(
        self,
        event,
        server_id,
        status,
        details=None,
    ):

        self.history.append({
            "event": event,
            "server_id": server_id,
            "status": status,
            "details": details or {},
            "timestamp": self._timestamp(),
        })

        self.history = self.history[-200:]

    # =====================================
    # OPERATION LOCK
    # =====================================

    async def _reserve_operation(self):

        async with self.lock:

            if self.running:
                return False

            self.running = True
            return True

    async def _release_operation(self):

        async with self.lock:
            self.running = False

    # =====================================
    # HEALTH CHECK
    # =====================================

    async def _wait_until_healthy(self, server_id):

        timeout = float(
            self.config["health_wait_timeout"]
        )

        interval = max(
            0.2,
            float(self.config["health_check_interval"]),
        )

        loop = asyncio.get_running_loop()
        started = loop.time()

        while loop.time() - started < timeout:

            server = await self._resolve(
                self.registry.get_server(server_id)
            )

            if (
                server
                and server.get("healthy") is True
                and not server.get("draining", False)
            ):
                return True

            await asyncio.sleep(interval)

        return False

    # =====================================
    # CONNECTION DRAINING
    # =====================================

    async def _wait_for_connections(self, server_id):

        timeout = float(
            self.config["drain_timeout"]
        )

        loop = asyncio.get_running_loop()
        started = loop.time()

        while loop.time() - started < timeout:

            server = await self._resolve(
                self.registry.get_server(server_id)
            )

            if server is None:
                return True

            connections = server.get("connections", 0)

            if (
                isinstance(connections, (int, float))
                and not isinstance(connections, bool)
                and connections <= 0
            ):
                return True

            await asyncio.sleep(0.5)

        return False

    # =====================================
    # MARK INSTANCE AS DRAINING
    # =====================================

    async def _start_draining(self, server_id):

        updated = await self._resolve(
            self.registry.set_draining(
                server_id,
                True,
            )
        )

        if not updated:
            raise RuntimeError(
                f"Could not mark instance as draining: {server_id}"
            )

        self.draining_instances.add(server_id)

        self._record(
            "instance_draining",
            server_id,
            "success",
        )

        return True

    # =====================================
    # RESTORE ORIGINAL INSTANCE
    # =====================================

    async def _restore_old_instance(self, server_id):

        old = await self._resolve(
            self.registry.get_server(server_id)
        )

        if old is None:
            return False

        restored = await self._resolve(
            self.registry.set_draining(
                server_id,
                False,
            )
        )

        if not restored:
            return False

        self.draining_instances.discard(server_id)

        self._record(
            "instance_restored",
            server_id,
            "success",
        )

        return True

    # =====================================
    # CLEANUP REPLACEMENT
    # =====================================

    async def _cleanup_replacement(self, replacement_id):

        try:

            replacement = await self._resolve(
                self.registry.get_server(replacement_id)
            )

            if replacement is not None:

                if not replacement.get("draining", False):

                    await self._resolve(
                        self.registry.set_draining(
                            replacement_id,
                            True,
                        )
                    )

                drained = await self._wait_for_connections(
                    replacement_id
                )

                if not drained:

                    logger.error(
                        "Replacement still has active connections: %s",
                        replacement_id,
                    )

                    return False

            # Call removal even if the registry entry is missing.
            # The Docker manager may still have a container to clean up.

            removed = await self._resolve(
                self.remove_instance(replacement_id)
            )

            if not removed:

                logger.error(
                    "Could not remove replacement: %s",
                    replacement_id,
                )

                return False

            self.draining_instances.discard(
                replacement_id
            )

            self._record(
                "replacement_removed",
                replacement_id,
                "success",
            )

            return True

        except Exception:

            logger.exception(
                "Replacement cleanup failed: %s",
                replacement_id,
            )

            return False

    # =====================================
    # ROLLBACK
    # =====================================

    async def _rollback(
        self,
        server_id,
        replacement_id,
        old_instance_draining,
        replacement_created,
        old_instance_removed,
    ):

        if old_instance_removed:
            logger.critical(
                "Original instance was already removed; automatic rollback is limited: %s",
                server_id,
            )
            return False

        success = True

        # Always restore the original instance if it still exists.
        if old_instance_draining:

            try:

                restored = await self._restore_old_instance(
                    server_id
                )

                if not restored:
                    success = False

                    logger.error(
                        "Original instance could not be restored: %s",
                        server_id,
                    )

            except Exception:

                success = False

                logger.exception(
                    "Original instance restoration failed: %s",
                    server_id,
                )

        # Remove the replacement when rollback is enabled.
        if (
            replacement_created
            and self.config["rollback_on_failure"]
        ):

            cleaned = await self._cleanup_replacement(
                replacement_id
            )

            if not cleaned:
                success = False

        return success

    # =====================================
    # UPDATE SINGLE INSTANCE - INTERNAL
    # =====================================

    async def _perform_update(
        self,
        server_id,
        new_version,
    ):

        old_server = await self._resolve(
            self.registry.get_server(server_id)
        )

        if not old_server:

            return {
                "status": "error",
                "message": "Original instance not found",
            }

        if not old_server.get("healthy"):

            return {
                "status": "error",
                "message": "Original instance is not healthy",
            }

        if old_server.get("draining", False):

            return {
                "status": "error",
                "message": "Original instance is already draining",
            }

        replacement_id = f"{server_id}-{new_version}"

        if not self._valid_server_id(replacement_id):

            return {
                "status": "error",
                "message": "Generated replacement ID is invalid",
            }

        existing = await self._resolve(
            self.registry.get_server(replacement_id)
        )

        if existing:

            return {
                "status": "error",
                "message": "Replacement instance already exists",
            }

        self.current_update = {
            "original": server_id,
            "replacement": replacement_id,
            "version": new_version,
            "status": "creating_replacement",
            "started_at": self._timestamp(),
            "completed_at": None,
            "error": None,
            "rollback_status": None,
        }

        self._record(
            "update_started",
            server_id,
            "running",
            {"new_version": new_version},
        )

        replacement_created = False
        old_instance_draining = False
        old_instance_removed = False

        try:

            # STEP 1: CREATE REPLACEMENT

            created = await self._resolve(
                self.create_replacement(
                    old_server.copy(),
                    replacement_id,
                    new_version,
                )
            )

            if not created:

                raise RuntimeError(
                    "Could not create replacement instance"
                )

            replacement_created = True

            if isinstance(created, dict):

                actual_id = created.get(
                    "id",
                    created.get(
                        "server_id",
                        replacement_id,
                    ),
                )

                if not self._valid_server_id(actual_id):

                    raise RuntimeError(
                        "Replacement returned an invalid instance ID"
                    )

                replacement_id = actual_id

                self.current_update["replacement"] = (
                    replacement_id
                )

            # STEP 2: VERIFY REPLACEMENT

            self.current_update["status"] = "checking_health"

            healthy = await self._wait_until_healthy(
                replacement_id
            )

            if not healthy:

                raise RuntimeError(
                    "Replacement instance did not become healthy"
                )

            self._record(
                "replacement_healthy",
                replacement_id,
                "success",
            )

            # STEP 3: DRAIN ORIGINAL INSTANCE

            self.current_update["status"] = (
                "draining_old_instance"
            )

            await self._start_draining(server_id)

            old_instance_draining = True

            drained = await self._wait_for_connections(
                server_id
            )

            if not drained:

                raise RuntimeError(
                    "Drain timeout: original instance still has active connections"
                )

            # STEP 4: REMOVE ORIGINAL INSTANCE

            self.current_update["status"] = (
                "removing_old_instance"
            )

            removed = await self._resolve(
                self.remove_instance(server_id)
            )

            if not removed:

                raise RuntimeError(
                    "Could not remove original instance"
                )

            old_instance_removed = True

            self.draining_instances.discard(
                server_id
            )

            # STEP 5: COMPLETE

            self.current_update["status"] = "completed"
            self.current_update["completed_at"] = (
                self._timestamp()
            )

            self._record(
                "update_completed",
                server_id,
                "success",
                {
                    "replacement": replacement_id,
                    "version": new_version,
                },
            )

            logger.info(
                "Rolling update completed: %s -> %s",
                server_id,
                replacement_id,
            )

            return {
                "status": "success",
                "message": "Rolling update completed",
                "old_instance": server_id,
                "new_instance": replacement_id,
                "version": new_version,
            }

        except asyncio.CancelledError:

            logger.warning(
                "Rolling update cancelled: %s",
                server_id,
            )

            self.current_update["status"] = "cancelled"
            self.current_update["error"] = "Update was cancelled"
            self.current_update["completed_at"] = (
                self._timestamp()
            )

            rollback_task = asyncio.create_task(
                self._rollback(
                    server_id,
                    replacement_id,
                    old_instance_draining,
                    replacement_created,
                    old_instance_removed,
                )
            )

            try:

                rollback_result = await asyncio.shield(
                    rollback_task
                )

                self.current_update["rollback_status"] = (
                    "success" if rollback_result else "incomplete"
                )

            except asyncio.CancelledError:

                logger.critical(
                    "Rollback is continuing in the background: %s",
                    server_id,
                )

                self.current_update["rollback_status"] = (
                    "running_in_background"
                )

            except Exception:

                logger.exception(
                    "Cancellation rollback failed: %s",
                    server_id,
                )

                self.current_update["rollback_status"] = "failed"

            self._record(
                "update_cancelled",
                server_id,
                "cancelled",
                {"replacement": replacement_id},
            )

            raise

        except Exception as error:

            logger.exception(
                "Rolling update failed for %s",
                server_id,
            )

            rollback_result = await self._rollback(
                server_id,
                replacement_id,
                old_instance_draining,
                replacement_created,
                old_instance_removed,
            )

            self.current_update["status"] = "failed"
            self.current_update["error"] = str(error)
            self.current_update["completed_at"] = (
                self._timestamp()
            )

            self.current_update["rollback_status"] = (
                "success" if rollback_result else "incomplete"
            )

            self._record(
                "update_failed",
                server_id,
                "error",
                {
                    "error": str(error),
                    "replacement": replacement_id,
                    "rollback_success": rollback_result,
                },
            )

            return {
                "status": "error",
                "message": str(error),
                "old_instance": server_id,
                "replacement_instance": replacement_id,
                "rollback_success": rollback_result,
            }

        finally:

            self.draining_instances.discard(
                server_id
            )

    # =====================================
    # UPDATE SINGLE INSTANCE
    # =====================================

    async def update_instance(
        self,
        server_id,
        new_version,
    ):

        if not self.config["enabled"]:

            return {
                "status": "error",
                "message": "Rolling updates are disabled",
            }

        if not self._valid_server_id(server_id):

            return {
                "status": "error",
                "message": "Invalid instance ID",
            }

        if not self._valid_version(new_version):

            return {
                "status": "error",
                "message": "Invalid application version",
            }

        reserved = await self._reserve_operation()

        if not reserved:

            return {
                "status": "error",
                "message": "Another rolling update is running",
            }

        try:

            return await self._perform_update(
                server_id.strip(),
                new_version.strip(),
            )

        finally:

            await self._release_operation()

    # =====================================
    # UPDATE ALL INSTANCES
    # =====================================

    async def update_all(self, new_version):

        if not self.config["enabled"]:

            return {
                "status": "error",
                "message": "Rolling updates are disabled",
                "results": [],
                "skipped": [],
            }

        if not self._valid_version(new_version):

            return {
                "status": "error",
                "message": "Invalid application version",
                "results": [],
                "skipped": [],
            }

        reserved = await self._reserve_operation()

        if not reserved:

            return {
                "status": "error",
                "message": "Another rolling update is running",
                "results": [],
                "skipped": [],
            }

        results = []
        skipped = []

        new_version = new_version.strip()

        try:

            docker_manager = self.docker_manager

            if docker_manager is None:

                return {
                    "status": "error",
                    "message": "Docker manager is unavailable",
                    "results": [],
                    "skipped": [],
                }

            managed_instances = await self._resolve(
                docker_manager.list_instances()
            )

            managed_ids = set()

            for item in managed_instances:

                if not isinstance(item, dict):
                    continue

                instance_id = item.get("id")

                if (
                    self._valid_server_id(instance_id)
                    and item.get("status") == "running"
                ):
                    managed_ids.add(instance_id)

            servers = await self._resolve(
                self.registry.get_all_servers()
            )

            eligible = []

            for server in servers:

                if not isinstance(server, dict):
                    continue

                server_id = server.get("id")

                if not self._valid_server_id(server_id):
                    continue

                if server_id not in managed_ids:

                    skipped.append({
                        "id": server_id,
                        "reason": (
                            "Instance is not a running Docker-managed instance"
                        ),
                    })

                    continue

                if not server.get("healthy"):

                    skipped.append({
                        "id": server_id,
                        "reason": "Instance is unhealthy",
                    })

                    continue

                if server.get("draining", False):

                    skipped.append({
                        "id": server_id,
                        "reason": "Instance is already draining",
                    })

                    continue

                eligible.append(server)

            if not eligible:

                return {
                    "status": "success",
                    "message": "No eligible instances to update",
                    "results": results,
                    "skipped": skipped,
                }

            batch_size = int(
                self.config["batch_size"]
            )

            batch_delay = float(
                self.config["batch_delay"]
            )

            # Updates remain sequential to preserve availability.

            for index in range(
                0,
                len(eligible),
                batch_size,
            ):

                batch = eligible[
                    index:index + batch_size
                ]

                for server in batch:

                    result = await self._perform_update(
                        server["id"],
                        new_version,
                    )

                    results.append(result)

                    if result.get("status") != "success":

                        return {
                            "status": "partial_failure",
                            "message": (
                                f"Update stopped at instance {server['id']}"
                            ),
                            "results": results,
                            "skipped": skipped,
                        }

                if index + batch_size < len(eligible):
                    await asyncio.sleep(batch_delay)

            return {
                "status": "success",
                "message": "All eligible instances updated",
                "results": results,
                "skipped": skipped,
            }

        except asyncio.CancelledError:

            logger.warning(
                "Update all operation cancelled"
            )

            raise

        except Exception as error:

            logger.exception(
                "Update all operation failed"
            )

            return {
                "status": "error",
                "message": str(error),
                "results": results,
                "skipped": skipped,
            }

        finally:

            await self._release_operation()

    # =====================================
    # STATUS
    # =====================================

    def get_status(self):

        return {
            "enabled": self.config["enabled"],
            "running": self.running,
            "current_update": (
                self.current_update.copy()
                if self.current_update
                else None
            ),
            "draining_instances": sorted(
                self.draining_instances
            ),
            "history": self.history[-50:],
            "total_updates": sum(
                1
                for item in self.history
                if item["event"] == "update_completed"
            ),
            "failed_updates": sum(
                1
                for item in self.history
                if item["event"] == "update_failed"
            ),
            "cancelled_updates": sum(
                1
                for item in self.history
                if item["event"] == "update_cancelled"
            ),
        }
