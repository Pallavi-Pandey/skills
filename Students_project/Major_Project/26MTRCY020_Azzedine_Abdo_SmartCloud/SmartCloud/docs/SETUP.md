# SmartCloud setup and run guide

This guide describes a local development setup. Run commands from the repository root unless a section says otherwise.

## 1. Prerequisites

Install Python 3.12, Node.js/npm, Git, and Docker Desktop (Windows with WSL2) or Docker Engine + Compose.

Verify installations:

```cmd
python --version
node --version
npm --version
git --version
docker --version
docker compose version
```

## 2. Python environment

```cmd
cd /d I:\project_dc\SmartCloud
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Start backend containers

```cmd
docker compose up -d --build
docker compose ps
```

Expected local backend mappings in the current Compose file:

- `http://127.0.0.1:8001`
- `http://127.0.0.1:8002`

Health checks:

```cmd
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8002/health
```

## 4. Start the load balancer/API

Open another terminal at the repository root, activate the environment, and run:

```cmd
cd /d I:\project_dc\SmartCloud
venv\Scripts\activate
python -m load_balancer.proxy
```

Keep this terminal open. The API/load-balancer listens on port `8080`.

Check:

```cmd
curl http://127.0.0.1:8080/lb-health
```

## 5. Start the frontend

Open another terminal:

```cmd
cd /d I:\project_dc\SmartCloud\frontend
npm install
npm run dev
```

Open the URL printed by Vite (normally `http://localhost:5173`).

## 6. Basic smoke test

PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/dashboard
Invoke-RestMethod "http://127.0.0.1:8080/work?duration=0.5"
```

## 7. Shut down

Stop the foreground Python/Vite processes with `Ctrl+C` in their respective terminals.

To stop only the Compose services when needed:

```cmd
docker compose down
```

Do not run `docker compose down` as a routine dashboard refresh; it stops the backend containers.
