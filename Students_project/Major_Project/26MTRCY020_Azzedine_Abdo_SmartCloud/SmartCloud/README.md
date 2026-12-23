# SmartCloud — Auto-Scaling Load Balancer with Cloud Bursting

SmartCloud is a Python- and React-based cloud-computing project for demonstrating load balancing, backend health monitoring, workload testing, auto-scaling concepts, and private/public cloud bursting.

> **Project status:** This repository documents the current development project. Some capabilities depend on the local runtime, configuration, Docker environment, and connected cloud-provider implementation. Do not interpret a registered backend entry as a newly provisioned cloud instance.

## Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Requirements](#requirements)
- [Run locally on Windows](#run-locally-on-windows)
- [Run the backend services with Docker Compose](#run-the-backend-services-with-docker-compose)
- [Open the dashboard](#open-the-dashboard)
- [Test the system](#test-the-system)
- [Configuration](#configuration)
- [Screenshots](#screenshots)
- [Troubleshooting](#troubleshooting)
- [Security notes](#security-notes)

## Overview

The project brings together the following areas:

- **Load balancing:** selectable Round Robin, Least Connections, and Weighted policies.
- **Backend registry:** register backend endpoints and track health and connection information.
- **Health and performance monitoring:** collect service and workload information for the dashboard.
- **Load testing:** generate workloads against the load-balancer endpoint.
- **Auto-scaling:** evaluate configured resource/performance signals and scaling rules.
- **Cloud bursting:** organize private and public capacity pools and track associated costs.
- **Cost and budget management:** display cost and budget information exposed by the application.
- **Frontend dashboard:** React interface for viewing and operating supported project features.

The exact behavior of each feature is determined by the implementation and configuration in this repository.

## Architecture

```text
                 Browser
                    |
             React / Vite UI
                :5173
                    |
              Vite API proxy
                    |
          SmartCloud Load Balancer
                :8080
                    |
          Backend registry / policy
               /          \
       Backend 1          Backend 2
        :8001               :8002
          \                  /
           Docker Compose network

  Monitoring, Auto-scaler, Cost Manager and
  Cloud-Bursting components provide supporting
  management and reporting functionality.
```

## Technology stack

- Python 3.12
- aiohttp
- Docker and Docker Compose
- React
- Vite
- Axios
- YAML configuration
- Matplotlib / system-monitoring dependencies where used by the project

## Project structure

```text
SmartCloud/
├── autoscaler/          # Auto-scaling configuration and engine
├── backend/             # HTTP backend, API and integration
├── cloud_bursting/      # Bursting and budget/cost management
├── config/              # Application settings and validation
├── data/                # Runtime data (keep generated/private data out of Git)
├── frontend/            # React + Vite dashboard
├── load_balancer/       # Registry, policies and proxy
├── load_testing/        # Workload generator and configuration
├── monitoring/          # Health, metrics, analytics and reports
├── rolling_update/      # Rolling update components
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Requirements

- Windows 10/11, Linux, or macOS
- Python 3.12 recommended
- Node.js and npm (use a current LTS release)
- Docker Desktop with the WSL2 backend on Windows, or Docker Engine + Compose on Linux
- Git

## Run locally on Windows

Open **CMD** in the repository directory:

```cmd
cd /d I:\project_dc\SmartCloud
```

Create and activate a virtual environment:

```cmd
python -m venv venv
venv\Scripts\activate
```

Install Python dependencies:

```cmd
pip install -r requirements.txt
```

Start the load balancer/API in one terminal:

```cmd
python -m load_balancer.proxy
```

Keep that terminal open. The load-balancer endpoint is expected at:

- `http://127.0.0.1:8080`

If your local setup starts the backend containers through Docker Compose, use the Docker section below instead of starting duplicate backend processes.

## Run the backend services with Docker Compose

From the repository root:

```cmd
docker compose up -d --build
```

Check container status:

```cmd
docker compose ps
```

The current Compose configuration maps the backend services to:

- Backend 1: `http://127.0.0.1:8001`
- Backend 2: `http://127.0.0.1:8002`

Check backend health:

```cmd
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8002/health
```

Stop the Compose services when you intentionally want to stop them:

```cmd
docker compose down
```

## Open the dashboard

Open a second CMD window:

```cmd
cd /d I:\project_dc\SmartCloud\frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal, normally:

- `http://localhost:5173`

The Vite development server proxies API requests to the local load balancer on port `8080`, as configured in `frontend/vite.config.js`.

## Test the system

### Check the load balancer

Open:

- `http://127.0.0.1:8080/lb-health`

### Send a sample workload

In PowerShell:

```powershell
Invoke-RestMethod "http://127.0.0.1:8080/work?duration=0.5"
```

### Read the dashboard API

```powershell
Invoke-RestMethod "http://127.0.0.1:8080/api/dashboard"
```

### Load testing through the UI

Use the **Load Testing** page in the dashboard and enter a small test first. Increase request count and concurrency gradually while monitoring backend health, latency, and errors.

### Load-balancer policies

Use the **Load Balancer** page to select one of the policies supported by the UI/API:

- `round_robin`
- `least_connections`
- `weighted`

## Configuration

Review these files before changing runtime behavior:

- `config/settings.yaml`
- `autoscaler/config.py`
- `load_testing/config.py`
- `cloud_bursting/config.py`
- `docker-compose.yml`
- `frontend/vite.config.js`

Use example values for public documentation. Never commit passwords, API tokens, private keys, personal data, or production connection strings.

## Screenshots

Add genuine screenshots captured from your running application to `docs/images/`. Suggested filenames:

| Screenshot | Suggested file |
|---|---|
| Main dashboard | `docs/images/dashboard.png` |
| Load balancer policies | `docs/images/load-balancer.png` |
| Instances page | `docs/images/instances.png` |
| Load testing results | `docs/images/load-testing.png` |
| Auto-scaling page | `docs/images/autoscaling.png` |
| Cloud bursting page | `docs/images/cloud-bursting.png` |
| Cost management | `docs/images/cost-management.png` |

Once the images are added, uncomment or add Markdown image links here, for example:

```markdown
![SmartCloud dashboard](docs/images/dashboard.png)
```

Only use screenshots from the actual running application; do not use mockups as evidence of implemented functionality.

## Troubleshooting

### Dashboard cannot connect to the backend

1. Confirm the load balancer is running on port `8080`.
2. Open `http://127.0.0.1:8080/lb-health`.
3. Confirm the backend health endpoints on ports `8001` and `8002`.
4. Check the terminal running the API for the actual traceback.

### Docker Desktop does not start

Check Docker Desktop and WSL2 status before rebuilding containers. Avoid deleting Docker data or resetting WSL as a first troubleshooting step.

### Frontend dependencies are missing

From `frontend/` run:

```cmd
npm install
```

Then restart Vite:

```cmd
npm run dev
```

## Security notes

- Keep `.env` files, tokens, credentials, certificates, and private configuration out of Git.
- Review `git status` before every commit.
- Do not publish real secrets in screenshots, logs, configuration files, or issue reports.
- The sample backend addresses in this documentation are local development endpoints, not public cloud endpoints.

## License

No license has been selected for this repository yet. Until a license is added, the project remains under the default copyright rules; do not assume others have permission to reuse, modify, or redistribute it.
