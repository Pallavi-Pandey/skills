
import logging
import math
import inspect

from aiohttp import web

logger = logging.getLogger("SmartCloud.API")


class SmartCloudAPI:

    def __init__(self, services):
        self.services = services

    # =====================================
    # SERVICE HELPERS
    # =====================================

    def service(self, name):
        return self.services.get(name)

    def unavailable(self, name):
        return web.json_response({
            "status": "error",
            "message": f"{name} service is not connected"
        }, status=503)

    async def resolve(self, value):
        if inspect.isawaitable(value):
            return await value
        return value

    async def call(self, obj, method_name, *args, **kwargs):
        method = getattr(obj, method_name, None)

        if not callable(method):
            raise RuntimeError(
                f"Service method is unavailable: {method_name}"
            )

        return await self.resolve(
            method(*args, **kwargs)
        )

    async def read_json(self, request):

        try:
            data = await request.json()

        except Exception:
            raise ValueError("Invalid JSON request body")

        if not isinstance(data, dict):
            raise ValueError("Request body must be an object")

        return data

    def success(self, data=None, **extra):

        result = {"status": "success"}

        if isinstance(data, dict):
            result.update(data)

        result.update(extra)

        return web.json_response(result)

    def error(self, message, status=400):

        return web.json_response({
            "status": "error",
            "message": str(message)
        }, status=status)

    @staticmethod
    def finite_number(value, name, minimum=None, maximum=None):

        if isinstance(value, bool):
            raise ValueError(f"{name} must be a number")

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be a valid number")

        if not math.isfinite(number):
            raise ValueError(f"{name} must be finite")

        if minimum is not None and number < minimum:
            raise ValueError(f"{name} must be at least {minimum}")

        if maximum is not None and number > maximum:
            raise ValueError(f"{name} cannot exceed {maximum}")

        return number

    # =====================================
    # DASHBOARD
    # =====================================

    async def dashboard(self, request):

        metrics = self.service("metrics_collector")
        registry = self.service("registry")
        autoscaler = self.service("autoscaler")
        bursting = self.service("cloud_bursting")
        costs = self.service("cost_manager")
        budget = self.service("budget_manager")

        if not metrics:
            return self.unavailable("Metrics collector")

        try:

            summary = await self.call(
                metrics,
                "get_summary"
            )

            instances = (
                await self.call(registry, "get_all_servers")
                if registry else []
            )

            healthy = [
                item for item in instances
                if item.get("healthy", False)
                and not item.get("draining", False)
            ]

            from load_balancer import proxy as proxy_module

            result = {
                "status": "success",

                "load_balancer": {
                    "status": "running",
                    "policy": proxy_module.CURRENT_POLICY,
                    "available_policies":
                        proxy_module.AVAILABLE_POLICIES
                },

                "metrics": summary,

                "instances": {
                    "total": len(instances),
                    "active": len(healthy),
                    "healthy": len(healthy),
                    "unhealthy": len(instances) - len(healthy),
                    "servers": instances
                },

                "autoscaling": (
                    autoscaler.get_status()
                    if autoscaler else {}
                ),

                "costs": (
                    costs.get_status()
                    if costs else {}
                ),

                "budget": (
                    budget.get_status()
                    if budget else {}
                ),

                "bursting": (
                    await self.call(bursting, "get_status")
                    if bursting else {}
                )
            }

            return web.json_response(result)

        except Exception:

            logger.exception("Dashboard retrieval failed")

            return self.error(
                "Could not retrieve dashboard data",
                500
            )

    # =====================================
    # LOAD BALANCER POLICY
    # =====================================

    async def load_balancer_policy(self, request):

        from load_balancer import proxy as proxy_module

        if request.method == "GET":

            return self.success({
                "policy": proxy_module.CURRENT_POLICY,
                "current_policy": proxy_module.CURRENT_POLICY,
                "available_policies":
                    proxy_module.AVAILABLE_POLICIES
            })

        if request.method != "PUT":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)

            policy = data.get("policy")

            allowed = {
                "round_robin",
                "least_connections",
                "weighted"
            }

            if not isinstance(policy, str):
                raise ValueError("Policy must be a string")

            policy = policy.strip().lower()

            if policy not in allowed:
                raise ValueError("Invalid load balancing policy")

            proxy_module.CURRENT_POLICY = policy

            logger.info(
                "Load balancing policy changed to %s",
                policy
            )

            return self.success({
                "policy": policy,
                "current_policy": policy
            })

        except ValueError as error:
            return self.error(error)

        except Exception:

            logger.exception("Load balancer policy update failed")

            return self.error(
                "Could not update load balancer policy",
                500
            )

    # =====================================
    # HEALTH
    # =====================================

    async def health(self, request):

        monitor = self.service("health_monitor")

        if not monitor:
            return self.unavailable("Health monitoring")

        try:

            result = await self.call(
                monitor,
                "get_status"
            )

            return web.json_response(result)

        except Exception:

            logger.exception("Health status retrieval failed")

            return self.error(
                "Could not retrieve health status",
                500
            )

    # =====================================
    # INSTANCES
    # =====================================

    async def instances(self, request):

        registry = self.service("registry")

        if not registry:
            return self.unavailable("Server registry")

        if request.method == "GET":

            try:

                instances = await self.call(
                    registry,
                    "get_all_servers"
                )

                return self.success({
                    "count": len(instances),
                    "instances": instances
                })

            except Exception:

                logger.exception("Instance retrieval failed")

                return self.error(
                    "Could not retrieve instances",
                    500
                )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)

            server_id = data.get(
                "server_id",
                data.get("id")
            )

            url = data.get("url")

            weight = data.get("weight", 1)
            pool = data.get("pool", "private")

            if (
                not isinstance(server_id, str)
                or not server_id.strip()
            ):
                raise ValueError("A valid server_id is required")

            if not isinstance(url, str):
                raise ValueError("A valid URL is required")

            from urllib.parse import urlparse

            parsed = urlparse(url)

            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or parsed.username
                or parsed.password
            ):
                raise ValueError("A valid HTTP or HTTPS URL is required")

            if isinstance(weight, bool):
                raise ValueError("Weight must be a positive integer")

            try:
                weight = int(weight)
            except (ValueError, TypeError):
                raise ValueError("Weight must be a positive integer")

            if weight < 1:
                raise ValueError("Weight must be a positive integer")

            if pool not in ("private", "public"):
                raise ValueError("Pool must be private or public")

            server_id = server_id.strip()

            result = await self.call(
                registry,
                "add_server",
                server_id=server_id,
                url=url.rstrip("/"),
                weight=weight,
                pool=pool
            )

            if not result:
                return self.error("Instance already exists", 409)

            return self.success({
                "message": "Instance registered",
                "instance_id": server_id,
                "instance": await self.call(
                    registry,
                    "get_server",
                    server_id
                )
            })

        except ValueError as error:
            return self.error(error)

        except Exception:

            logger.exception("Instance registration failed")

            return self.error(
                "Instance registration failed",
                500
            )

    # =====================================
    # DELETE INSTANCE
    # =====================================

    async def delete_instance(self, request):

        registry = self.service("registry")

        if not registry:
            return self.unavailable("Server registry")

        instance_id = request.match_info.get("instance_id")

        if not instance_id:
            return self.error("Instance ID is required")

        try:

            server = await self.call(
                registry,
                "get_server",
                instance_id
            )

            if not server:
                return self.error("Instance not found", 404)

            if server.get("pool") == "public":
                return self.error(
                    "Public instances must be removed through Cloud Bursting",
                    409
                )

            service_manager = self.service("service_manager")

            if service_manager:
                result = await self.call(
                    service_manager,
                    "remove_instance",
                    instance_id
                )

            else:

                docker_manager = self.service("docker_manager")

                if (
                    docker_manager
                    and instance_id in docker_manager.instances
                ):
                    result = await self.call(
                        docker_manager,
                        "remove_instance",
                        instance_id
                    )
                else:
                    result = await self.call(
                        registry,
                        "remove_server",
                        instance_id
                    )

            if not result:
                return self.error(
                    "Instance could not be removed",
                    409
                )

            return self.success({
                "message": "Instance removed",
                "instance_id": instance_id
            })

        except Exception:

            logger.exception("Instance deletion failed")

            return self.error(
                "Could not remove instance",
                500
            )

    # =====================================
    # AUTO SCALING
    # =====================================

    async def autoscaling(self, request):

        scaler = self.service("autoscaler")

        if not scaler:
            return self.unavailable("Auto scaling")

        if request.method == "GET":
            return web.json_response(scaler.get_status())

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)
            action = data.get("action")

            if action == "start":
                result = await self.resolve(scaler.start())

            elif action == "stop":
                result = await self.call(scaler, "stop")

            elif action == "scale_out":

                callback = getattr(
                    scaler,
                    "scale_out_callback",
                    None
                )

                if not callback:
                    raise RuntimeError("Scale out callback unavailable")

                result = await self.resolve(callback())

            elif action == "scale_in":

                callback = getattr(
                    scaler,
                    "scale_in_callback",
                    None
                )

                if not callback:
                    raise RuntimeError("Scale in callback unavailable")

                result = await self.resolve(callback())

            else:
                raise ValueError("Invalid autoscaling action")

            return self.success({
                "action": action,
                "result": result,
                "autoscaling": scaler.get_status()
            })

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Auto scaling failed")

            return self.error(
                "Auto scaling operation failed",
                500
            )

    # =====================================
    # CLOUD BURSTING
    # =====================================

    async def bursting(self, request):

        manager = self.service("cloud_bursting")

        if not manager:
            return self.unavailable("Cloud bursting")

        if request.method == "GET":

            return web.json_response(
                await self.call(manager, "get_status")
            )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)
            action = data.get("action")

            if action == "scale_out":
                result = await self.call(
                    manager,
                    "scale_out_public"
                )

            elif action == "scale_in":
                result = await self.call(
                    manager,
                    "scale_in_public"
                )

            else:
                raise ValueError("Invalid bursting action")

            service_manager = self.service("service_manager")

            if service_manager:
                await service_manager.sync_budget_spending()

            return self.success({
                "action": action,
                "result": result,
                "bursting": await self.call(manager, "get_status")
            })

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Cloud bursting failed")

            return self.error(
                "Cloud bursting operation failed",
                500
            )

    # =====================================
    # ROLLING UPDATES
    # =====================================

    async def rolling_updates(self, request):

        manager = self.service("rolling_manager")

        if not manager:
            return self.unavailable("Rolling updates")

        if request.method == "GET":

            return web.json_response(
                manager.get_status()
            )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)

            version = data.get("version")
            instance_id = data.get("instance_id")

            if (
                not isinstance(version, str)
                or not version.strip()
                or len(version.strip()) > 50
            ):
                raise ValueError("A valid version is required")

            if instance_id is not None and (
                not isinstance(instance_id, str)
                or not instance_id.strip()
            ):
                raise ValueError("Invalid instance ID")

            if instance_id:
                result = await self.call(
                    manager,
                    "update_instance",
                    instance_id,
                    version.strip()
                )
            else:
                result = await self.call(
                    manager,
                    "update_all",
                    version.strip()
                )

            status = (
                200
                if isinstance(result, dict)
                and result.get("status") == "success"
                else 400
            )

            return web.json_response(result, status=status)

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Rolling update failed")

            return self.error("Rolling update failed", 500)

    # =====================================
    # DOCKER INSTANCES
    # =====================================

    async def docker_instances(self, request):

        manager = self.service("docker_manager")

        if not manager:
            return self.unavailable("Docker manager")

        try:

            instances = await self.call(
                manager,
                "list_instances"
            )

            return self.success({
                "total": len(instances),
                "instances": instances
            })

        except Exception:

            logger.exception("Docker instances retrieval failed")

            return self.error(
                "Could not retrieve Docker instances",
                500
            )

    # =====================================
    # LOAD TESTING
    # =====================================

    async def load_testing(self, request):

        generator = self.service("load_generator")

        if not generator:
            return self.unavailable("Load testing")

        if request.method == "GET":

            return web.json_response(
                generator.get_status()
            )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)
            action = data.get("action", "run")

            if action == "stop":

                result = await self.call(
                    generator,
                    "stop_test"
                )

                status = (
                    200
                    if isinstance(result, dict)
                    and result.get("status") == "success"
                    else 409
                )

                return web.json_response(result, status=status)

            if action != "run":
                raise ValueError("Invalid load testing action")

            config = getattr(generator, "config", None)

            if not isinstance(config, dict):
                raise RuntimeError("Load testing configuration unavailable")

            result = await self.call(
                generator,
                "run_test",
                pattern=data.get(
                    "pattern",
                    config["default_pattern"]
                ),
                concurrency=data.get(
                    "concurrency",
                    config["default_concurrency"]
                ),
                duration=data.get(
                    "duration",
                    config["default_test_duration"]
                ),
                workload_duration=data.get(
                    "workload_duration",
                    config["default_duration"]
                ),
                max_concurrency=data.get("max_concurrency")
            )

            status = (
                200
                if isinstance(result, dict)
                and result.get("status") == "success"
                else 400
            )

            return web.json_response(result, status=status)

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Load testing failed")

            return self.error(
                "Load test execution failed",
                500
            )

    # =====================================
    # ANALYTICS
    # =====================================

    async def analytics(self, request):

        engine = self.service("analytics")

        if not engine:
            return self.unavailable("Analytics")

        try:

            limit = int(request.query.get("limit", "100"))

            if limit < 1 or limit > 10000:
                raise ValueError

            snapshots = await self.call(
                engine,
                "get_recent_snapshots",
                limit
            )

            summary = await self.call(
                engine,
                "get_summary"
            )

            return self.success({
                "summary": summary,
                "snapshots": snapshots
            })

        except ValueError:
            return self.error("Invalid limit")

        except Exception:

            logger.exception("Analytics retrieval failed")

            return self.error(
                "Analytics retrieval failed",
                500
            )

    # =====================================
    # METRICS
    # =====================================

    async def metrics(self, request):

        collector = self.service("metrics_collector")

        if not collector:
            return self.unavailable("Metrics collector")

        try:

            result = await self.call(
                collector,
                "get_summary"
            )

            return web.json_response(result)

        except Exception:

            logger.exception("Metrics retrieval failed")

            return self.error(
                "Metrics retrieval failed",
                500
            )

    async def metrics_history(self, request):

        collector = self.service("metrics_collector")

        if not collector:
            return self.unavailable("Metrics collector")

        try:

            limit = int(request.query.get("limit", "100"))

            if limit < 1 or limit > 1000:
                raise ValueError

            result = await self.call(
                collector,
                "get_history",
                limit
            )

            return web.json_response(result)

        except ValueError:
            return self.error("Invalid limit")

        except Exception:

            logger.exception("Metrics history retrieval failed")

            return self.error(
                "Metrics history retrieval failed",
                500
            )

    # =====================================
    # PERFORMANCE
    # =====================================

    async def performance(self, request):

        monitor = self.service("performance_monitor")

        if not monitor:
            return self.unavailable("Performance monitor")

        if request.method != "GET":
            return self.error(
                "Method not allowed",
                405
            )

        try:

            return web.json_response(
                monitor.get_status()
            )

        except Exception:

            logger.exception("Performance retrieval failed")

            return self.error(
                "Performance retrieval failed",
                500
            )

    # =====================================
    # SYSTEM
    # =====================================

    async def system(self, request):

        monitor = self.service("system_monitor")

        if not monitor:
            return self.unavailable("System monitor")

        try:

            return web.json_response(
                monitor.get_status()
            )

        except Exception:

            logger.exception("System status retrieval failed")

            return self.error(
                "System status retrieval failed",
                500
            )

    # =====================================
    # SNAPSHOTS
    # =====================================

    async def snapshots(self, request):

        collector = self.service("snapshot_collector")

        if not collector:
            return self.unavailable("Snapshot collector")

        try:

            return web.json_response(
                collector.get_status()
            )

        except Exception:

            logger.exception("Snapshot retrieval failed")

            return self.error(
                "Snapshot retrieval failed",
                500
            )

    # =====================================
    # ALERTS
    # =====================================

    async def alerts(self, request):

        manager = self.service("alert_manager")

        if not manager:
            return self.unavailable("Alert manager")

        if request.method == "GET":

            return self.success({
                "active": manager.get_active_alerts(),
                "history": manager.get_history()
            })

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)

            metric = data.get("metric")
            threshold = data.get("threshold")

            if metric is None or threshold is None:
                raise ValueError("metric and threshold are required")

            result = manager.update_threshold(
                metric,
                threshold
            )

            return web.json_response(result)

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Alert update failed")

            return self.error("Alert update failed", 500)

    # =====================================
    # NOTIFICATIONS
    # =====================================

    async def notifications(self, request):

        manager = self.service("notification_manager")

        if not manager:
            return self.unavailable("Notification manager")

        if request.method == "GET":

            try:

                result = await self.call(
                    manager,
                    "get_notifications"
                )

                return web.json_response(result)

            except Exception:

                logger.exception("Notification retrieval failed")

                return self.error(
                    "Notification retrieval failed",
                    500
                )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)
            action = data.get("action")

            if action == "mark_read":

                result = await self.call(
                    manager,
                    "mark_as_read",
                    data.get("notification_id", "")
                )

            elif action == "mark_all_read":

                result = await self.call(
                    manager,
                    "mark_all_as_read"
                )

            elif action == "delete":

                result = await self.call(
                    manager,
                    "delete_notification",
                    data.get("notification_id", "")
                )

            elif action == "clear":

                result = await self.call(
                    manager,
                    "clear_notifications"
                )

            elif action == "send":

                result = await self.call(
                    manager,
                    "send_notification",
                    title=data.get("title", "SmartCloud"),
                    message=data.get("message", ""),
                    severity=data.get("severity", "info"),
                    category=data.get("category", "system"),
                    metadata=data.get("metadata")
                )

            else:
                raise ValueError("Invalid notification action")

            return self.success({"result": result})

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Notification operation failed")

            return self.error(
                "Notification operation failed",
                500
            )

    # =====================================
    # COSTS
    # =====================================

    async def costs(self, request):

        manager = self.service("cost_manager")

        if not manager:
            return self.unavailable("Cost management")

        try:

            return web.json_response(
                manager.get_status()
            )

        except Exception:

            logger.exception("Cost retrieval failed")

            return self.error("Cost retrieval failed", 500)

    # =====================================
    # BUDGET
    # =====================================

    async def budget(self, request):

        manager = self.service("budget_manager")

        if not manager:
            return self.unavailable("Budget management")

        if request.method == "GET":

            return web.json_response(
                manager.get_status()
            )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)

            spending = data.get(
                "spending",
                data.get("amount")
            )

            spending = self.finite_number(
                spending,
                "Spending",
                minimum=0
            )

            service_manager = self.service("service_manager")

            # Budget API is an administrative override.
            result = manager.update_spending(spending)

            return self.success({
                "result": result,
                "budget": manager.get_status()
            })

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Budget update failed")

            return self.error("Budget update failed", 500)

    # =====================================
    # COST REPORT
    # =====================================

    async def cost_report(self, request):

        manager = self.service("cost_report")

        if not manager:
            return self.unavailable("Cost report")

        if request.method == "GET":

            try:
                return web.json_response(
                    manager.list_reports()
                )
            except Exception:

                logger.exception("Cost report listing failed")

                return self.error(
                    "Could not list cost reports",
                    500
                )

        if request.method != "POST":
            return self.error("Method not allowed", 405)

        try:

            cost_manager = self.service("cost_manager")
            budget_manager = self.service("budget_manager")
            bursting_manager = self.service("cloud_bursting")

            if not all((
                cost_manager,
                budget_manager,
                bursting_manager
            )):
                return self.unavailable("Cost report dependencies")

            result = await self.call(
                manager,
                "generate_report",
                cost_data=cost_manager.get_status(),
                budget_data=budget_manager.get_status(),
                bursting_data=await self.call(
                    bursting_manager,
                    "get_status"
                )
            )

            return web.json_response(result)

        except Exception:

            logger.exception("Cost report generation failed")

            return self.error(
                "Cost report generation failed",
                500
            )

    # =====================================
    # SETTINGS
    # =====================================

    async def settings(self, request):

        manager = self.service("settings_manager")

        if not manager:
            return self.unavailable("Settings")

        if request.method == "GET":

            try:
                return web.json_response(
                    manager.get_all()
                )
            except Exception:

                logger.exception("Settings retrieval failed")

                return self.error(
                    "Could not retrieve settings",
                    500
                )

        if request.method != "PUT":
            return self.error("Method not allowed", 405)

        try:

            data = await self.read_json(request)

            section = data.get("section")
            values = data.get("values")

            if (
                not isinstance(section, str)
                or not section.strip()
                or not isinstance(values, dict)
            ):
                raise ValueError(
                    "A valid section and values object are required"
                )

            updated = manager.update_section(
                section.strip(),
                values
            )

            return self.success({
                "section": section.strip(),
                "settings": updated
            })

        except (ValueError, TypeError) as error:
            return self.error(error)

        except Exception:

            logger.exception("Settings update failed")

            return self.error(
                "Could not update settings",
                500
            )

    # =====================================
    # ROUTES
    # =====================================

    def register_routes(self, app):

        routes = [

            ("GET", "/api/dashboard", self.dashboard),

            ("*", "/api/load-balancer/policy",
             self.load_balancer_policy),

            ("*", "/api/health", self.health),

            ("*", "/api/autoscaling", self.autoscaling),

            ("*", "/api/bursting", self.bursting),

            ("*", "/api/rolling-updates",
             self.rolling_updates),

            ("*", "/api/instances", self.instances),

            ("DELETE", "/api/instances/{instance_id}",
             self.delete_instance),

            ("GET", "/api/docker/instances",
             self.docker_instances),

            ("*", "/api/load-testing", self.load_testing),

            ("GET", "/api/analytics", self.analytics),

            ("GET", "/api/metrics", self.metrics),

            ("GET", "/api/metrics/history",
             self.metrics_history),

            ("*", "/api/performance", self.performance),

            ("GET", "/api/system", self.system),

            ("GET", "/api/snapshots", self.snapshots),

            ("*", "/api/alerts", self.alerts),

            ("*", "/api/notifications", self.notifications),

            ("GET", "/api/costs", self.costs),

            ("*", "/api/budget", self.budget),

            ("*", "/api/cost-report", self.cost_report),

            ("*", "/api/settings", self.settings),
        ]

        for method, path, handler in routes:
            app.router.add_route(
                method,
                path,
                handler
            )

        logger.info(
            "SmartCloud API routes registered: %s",
            len(routes)
        )
