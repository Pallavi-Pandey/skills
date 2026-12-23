
import logging

from backend.services import create_services
from backend.api import SmartCloudAPI


logger = logging.getLogger("SmartCloud.Integration")


def configure_smartcloud(app, registry):
    """
    Integrate SmartCloud services and API routes
    with the existing load balancer application.
    """

    services = create_services(registry)

    # Make the shared registry available to API handlers.
    services["registry"] = registry

    api = SmartCloudAPI(services)

    app["smartcloud_services"] = services

    api.register_routes(app)

    # =====================================
    # STARTUP
    # =====================================

    async def startup(application):

        manager = services.get("service_manager")

        try:

            if manager:
                await manager.initialize()
                await manager.start_monitoring()

            else:
                docker_manager = services.get("docker_manager")

                if docker_manager:
                    await docker_manager.initialize()

                health_monitor = services.get("health_monitor")

                if health_monitor:
                    await health_monitor.start()

            autoscaler = services.get("autoscaler")

            if autoscaler:
                result = autoscaler.start()

                if hasattr(result, "__await__"):
                    await result

            logger.info(
                "All SmartCloud services started successfully"
            )

        except Exception:

            logger.exception(
                "SmartCloud startup failed"
            )

            if manager:
                try:
                    await manager.close()
                except Exception:
                    logger.exception(
                        "Startup rollback failed"
                    )

            else:

                autoscaler = services.get("autoscaler")

                if autoscaler:
                    try:
                        await autoscaler.stop()
                    except Exception:
                        logger.exception(
                            "AutoScaler rollback failed"
                        )

                health_monitor = services.get("health_monitor")

                if health_monitor:
                    try:
                        await health_monitor.stop()
                    except Exception:
                        logger.exception(
                            "Health monitor rollback failed"
                        )

                docker_manager = services.get("docker_manager")

                if docker_manager:
                    try:
                        await docker_manager.close()
                    except Exception:
                        logger.exception(
                            "Docker rollback failed"
                        )

            raise

    # =====================================
    # CLEANUP
    # =====================================

    async def cleanup(application):

        logger.info(
            "Stopping SmartCloud services"
        )

        manager = services.get("service_manager")

        if manager:

            try:
                await manager.close()

                logger.info(
                    "SmartCloud services stopped successfully"
                )

            except Exception:
                logger.exception(
                    "SmartCloud shutdown failed"
                )

            return

        autoscaler = services.get("autoscaler")

        if autoscaler:
            try:
                await autoscaler.stop()
            except Exception:
                logger.exception(
                    "Failed to stop AutoScaler"
                )

        for service_name in (
            "snapshot_collector",
            "performance_monitor",
            "health_monitor"
        ):

            service = services.get(service_name)

            if service:
                try:
                    await service.stop()
                except Exception:
                    logger.exception(
                        "Failed to stop %s",
                        service_name
                    )

        load_generator = services.get("load_generator")

        if load_generator:
            try:
                if getattr(load_generator, "running", False):
                    await load_generator.stop_test()
            except Exception:
                logger.exception(
                    "Failed to stop load generator"
                )

        docker_manager = services.get("docker_manager")

        if docker_manager:
            try:
                await docker_manager.close()
            except Exception:
                logger.exception(
                    "Failed to close Docker manager"
                )

        logger.info(
            "SmartCloud cleanup completed"
        )

    # =====================================
    # REGISTER LIFECYCLE
    # =====================================

    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)

    logger.info(
        "SmartCloud API integration configured"
    )

    return services
