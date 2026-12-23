# SmartCloud architecture notes

## Main request path

1. A user opens the React/Vite frontend.
2. Vite forwards `/api`, `/proxy`, and `/lb-health` requests to the local SmartCloud service on port `8080`.
3. The load-balancer proxy consults the backend registry and selects an eligible backend according to the active policy.
4. The selected backend handles the request and returns a response.
5. Monitoring and dashboard API components expose health, metrics, scaling, bursting, and cost information.

## Main components

| Component | Responsibility |
|---|---|
| `frontend/` | React dashboard and API client |
| `backend/` | aiohttp application, API routes, and service integration |
| `load_balancer/` | Backend registry, balancing algorithms, and reverse proxy |
| `autoscaler/` | Scaling configuration and decision engine |
| `cloud_bursting/` | Private/public pool and bursting/cost logic |
| `load_testing/` | Workload generation and test configuration |
| `monitoring/` | Health, metrics, analytics, reports, and notifications |
| `rolling_update/` | Rolling update management |

## Load-balancing policies

- **Round Robin:** cycles through eligible registered backends.
- **Least Connections:** selects a backend based on active connection count.
- **Weighted:** uses configured backend weights when selecting a backend.

The exact selection behavior is implemented in `load_balancer/algorithms.py`.

## Runtime topology

The checked-in Compose configuration runs two backend containers and maps their internal port `8001` to host ports `8001` and `8002`.

The local load balancer runs separately and listens on port `8080`. The frontend development server normally listens on port `5173`.

## Important integration distinction

A backend registered in the load-balancer registry is not necessarily a newly provisioned machine or cloud instance. A registry record may simply point to an existing endpoint. Actual infrastructure provisioning, cloud credentials, and provider APIs must be configured and verified separately.

Likewise, displaying an auto-scaling or cloud-bursting status in the dashboard does not by itself prove that a real cloud provider has created or deleted infrastructure. Validate the relevant manager, provider integration, and runtime logs before describing those actions as production provisioning.
