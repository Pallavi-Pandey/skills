
import asyncio
import logging
import time

from aiohttp import (
    web,
    ClientSession,
    ClientTimeout,
    ClientError,
    TCPConnector,
)

from load_balancer.algorithms import LoadBalancerAlgorithms
from load_balancer.registry import ServerRegistry
from backend.integration import configure_smartcloud


# =====================================
# LOGGING
# =====================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("SmartCloud.LoadBalancer")


# =====================================
# GLOBAL CONFIGURATION
# =====================================

metrics = {
    "total_requests": 0,
    "completed_requests": 0,
    "total_latency_ms": 0.0,
    "errors": 0,
}

registry = ServerRegistry()
algorithms = LoadBalancerAlgorithms()

CURRENT_POLICY = "weighted"

AVAILABLE_POLICIES = [
    "round_robin",
    "least_connections",
    "weighted",
]

client_session = None
services = {}


# =====================================
# METRICS
# =====================================

def record_request(started, failed=False):

    elapsed = (
        time.perf_counter() - started
    ) * 1000

    metrics["completed_requests"] += 1
    metrics["total_latency_ms"] += elapsed

    if failed:
        metrics["errors"] += 1

    return elapsed


def get_metrics():

    total = metrics["total_requests"]
    completed = metrics["completed_requests"]

    return {
        "total_requests": total,
        "completed_requests": completed,

        "avg_latency_ms": round(
            metrics["total_latency_ms"] / completed
            if completed else 0,
            2,
        ),

        "errors": metrics["errors"],

        "error_rate": round(
            metrics["errors"] / total * 100
            if total else 0,
            2,
        ),

        "active_requests": max(
            0,
            total - completed,
        ),
    }


async def record_service_metrics(
    latency_ms,
    status_code,
    server_id=None,
):

    collector = services.get("metrics_collector")

    if not collector:
        return

    try:
        await collector.record_request(
            latency_ms=latency_ms,
            status_code=status_code,
            server_id=server_id,
        )

    except Exception:
        logger.exception(
            "Metrics collector update failed"
        )


# =====================================
# LOAD BALANCER SELECTION
# =====================================

def select_server(servers):

    if not servers:
        return None

    if CURRENT_POLICY == "round_robin":
        return algorithms.round_robin(servers)

    if CURRENT_POLICY == "least_connections":
        return algorithms.least_connections(servers)

    if CURRENT_POLICY == "weighted":
        return algorithms.weighted_round_robin(servers)

    logger.error(
        "Unsupported load balancing policy: %s",
        CURRENT_POLICY,
    )

    return None


# =====================================
# STARTUP
# =====================================

async def startup(app):
    global client_session

    try:

        connector = TCPConnector(
            limit=500,
            limit_per_host=100,
            enable_cleanup_closed=True,
        )

        client_session = ClientSession(
            connector=connector,
            timeout=ClientTimeout(
                total=10,
                connect=3,
                sock_read=7,
            ),
        )

        static_servers = [
            {
                "id": "server-1",
                "url": "http://127.0.0.1:8001",
                "weight": 1,
                "pool": "private",
            },
            {
                "id": "server-2",
                "url": "http://127.0.0.1:8002",
                "weight": 2,
                "pool": "private",
            },
        ]

        for server in static_servers:

            existing = await registry.get_server(
                server["id"]
            )

            if existing:
                continue

            await registry.add_server(
                server_id=server["id"],
                url=server["url"],
                weight=server["weight"],
                pool=server["pool"],
            )

        # =================================
        # INITIAL BACKEND HEALTH CHECK
        # =================================

        for server in static_servers:

            server_id = server["id"]
            health_url = server["url"] + "/health"

            try:

                async with client_session.get(
                    health_url
                ) as response:

                    if response.status == 200:

                        await registry.set_health(
                            server_id,
                            True,
                            "Healthy",
                        )

                        logger.info(
                            "Backend %s is healthy",
                            server_id,
                        )

                    else:

                        await registry.set_health(
                            server_id,
                            False,
                            f"Health check returned {response.status}",
                        )

                        logger.warning(
                            "Backend %s health check failed: HTTP %s",
                            server_id,
                            response.status,
                        )

            except (
                asyncio.TimeoutError,
                ClientError,
            ) as error:

                await registry.set_health(
                    server_id,
                    False,
                    "Initial health check failed",
                )

                logger.warning(
                    "Backend %s is unavailable: %s",
                    server_id,
                    error,
                )

        logger.info(
            "SmartCloud Load Balancer started"
        )

        logger.info(
            "Current policy: %s",
            CURRENT_POLICY,
        )

    except Exception:

        if (
            client_session
            and not client_session.closed
        ):
            await client_session.close()

        client_session = None

        logger.exception(
            "Load Balancer startup failed"
        )

        raise


# =====================================
# CLEANUP
# =====================================

async def cleanup(app):
    global client_session

    if (
        client_session
        and not client_session.closed
    ):

        await client_session.close()

    client_session = None

    logger.info(
        "Load Balancer HTTP session closed"
    )


# =====================================
# LOAD BALANCER HEALTH
# =====================================

async def health(request):

    healthy_servers = await registry.get_servers()

    all_servers = await registry.get_all_servers()

    return web.json_response({
        "status": "healthy",
        "service": "SmartCloud Load Balancer",
        "policy": CURRENT_POLICY,

        "healthy_backends": len(healthy_servers),
        "total_backends": len(all_servers),

        "metrics": get_metrics(),
    })


# =====================================
# REQUEST HEADERS
# =====================================

def get_request_headers(request):

    excluded = {
        "host",
        "content-length",
        "connection",
        "transfer-encoding",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "upgrade",
    }

    connection_tokens = {
        token.strip().lower()
        for token in request.headers.get(
            "Connection",
            "",
        ).split(",")
        if token.strip()
    }

    excluded.update(connection_tokens)

    return {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in excluded
    }


# =====================================
# RESPONSE HEADERS
# =====================================

def get_response_headers(response):

    excluded = {
        "connection",
        "content-length",
        "transfer-encoding",
        "content-encoding",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "upgrade",
    }

    connection_tokens = {
        token.strip().lower()
        for token in response.headers.get(
            "Connection",
            "",
        ).split(",")
        if token.strip()
    }

    excluded.update(connection_tokens)

    return {
        key: value
        for key, value in response.headers.items()
        if key.lower() not in excluded
    }


# =====================================
# PROXY REQUEST WITH FAILOVER
# =====================================

async def proxy_request(request):

    started = time.perf_counter()

    metrics["total_requests"] += 1

    failed = False
    status_code = 500
    selected_server_id = None

    attempted_servers = set()

    try:

        # =================================
        # SESSION CHECK
        # =================================

        if (
            client_session is None
            or client_session.closed
        ):

            failed = True
            status_code = 503

            return web.json_response(
                {
                    "error": (
                        "Load balancer HTTP session unavailable"
                    )
                },
                status=503,
            )

        # =================================
        # SERVER DISCOVERY
        # =================================

        servers = await registry.get_servers()

        if not servers:

            failed = True
            status_code = 503

            return web.json_response(
                {
                    "error": (
                        "No healthy backend servers available"
                    )
                },
                status=503,
            )

        # =================================
        # REQUEST PREPARATION
        # =================================

        request_body = await request.read()

        request_headers = get_request_headers(
            request
        )

        last_error = None

        # =================================
        # FAILOVER LOOP
        # =================================

        while len(attempted_servers) < len(servers):

            available = [
                server
                for server in servers
                if server["id"] not in attempted_servers
            ]

            server = select_server(available)

            if server is None:
                break

            server_id = server["id"]

            attempted_servers.add(server_id)

            # =================================
            # CONNECTION REGISTRATION
            # =================================

            registered = await registry.increment_connections(
                server_id
            )

            if not registered:

                logger.info(
                    "Skipping unavailable or draining backend: %s",
                    server_id,
                )

                continue

            # Set only after successful registration.
            selected_server_id = server_id

            target_url = (
                server["url"]
                + request.rel_url.path_qs
            )

            try:

                async with client_session.request(
                    method=request.method,
                    url=target_url,
                    headers=request_headers,
                    data=request_body,
                    allow_redirects=False,
                ) as response:

                    body = await response.read()

                    status_code = response.status

                    # HTTP 4xx/5xx responses are returned
                    # to the client without connection failover.
                    failed = status_code >= 500

                    return web.Response(
                        body=body,
                        status=status_code,
                        headers=get_response_headers(
                            response
                        ),
                    )

            except (
                asyncio.TimeoutError,
                ClientError,
            ) as error:

                last_error = error

                failed = True

                logger.warning(
                    "Backend %s failed: %s",
                    server_id,
                    error,
                )

                await registry.set_health(
                    server_id,
                    False,
                    "Backend connection failed",
                )

            finally:

                await registry.decrement_connections(
                    server_id
                )

        # =================================
        # ALL BACKENDS FAILED
        # =================================

        failed = True
        status_code = 503

        logger.error(
            "All available backends failed: %s",
            last_error,
        )

        return web.json_response(
            {
                "error": (
                    "All backend servers are unavailable"
                ),
                "attempted_servers": list(
                    attempted_servers
                ),
            },
            status=503,
        )

    except asyncio.CancelledError:

        failed = True
        status_code = 503

        raise

    except Exception:

        failed = True
        status_code = 500

        logger.exception(
            "Unexpected proxy error"
        )

        return web.json_response(
            {
                "error": "Internal load balancer error"
            },
            status=500,
        )

    finally:

        elapsed = record_request(
            started,
            failed=failed,
        )

        await record_service_metrics(
            latency_ms=elapsed,
            status_code=status_code,
            server_id=selected_server_id,
        )


# =====================================
# APPLICATION
# =====================================

app = web.Application(
    client_max_size=10 * 1024 * 1024,
)

# Register SmartCloud services and API routes.
services = configure_smartcloud(
    app,
    registry,
)

# Load balancer health endpoint.
app.router.add_get(
    "/lb-health",
    health,
)

# Lifecycle handlers.
app.on_startup.append(startup)
app.on_cleanup.append(cleanup)

# The catch-all proxy route must remain last.
app.router.add_route(
    "*",
    "/{path:.*}",
    proxy_request,
)


# =====================================
# RUN SERVER
# =====================================

if __name__ == "__main__":

    web.run_app(
        app,
        host="0.0.0.0",
        port=8080,
    )
