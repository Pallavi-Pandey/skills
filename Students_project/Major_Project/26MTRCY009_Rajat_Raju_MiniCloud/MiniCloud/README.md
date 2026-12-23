# MiniCloud • Project 4.1

A local Flask PaaS for trusted coursework. Python runs the portal on the Mac. Docker runs only the workloads. The proxy and usage collector start with the portal. Use a single process.

## Quick start on Apple Silicon

Install Python 3.12 and Docker Desktop for Apple Silicon. Launch Docker Desktop and wait for its engine. In Terminal, change into this directory. Use python3 in place of python3.12 if it is already Python 3.12.

```bash
docker info
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
LIVE_DOCKER=1 python -m unittest -v
python app.py
```

The first suite uses an in-memory database and simulated Docker operations. The second suite builds real images, checks resource limits and Notes persistence, and removes its own deployments. Use only a local Docker engine. Network access to Docker Hub and PyPI is needed. No AWS account or environment file is needed.

Open http://127.0.0.1:5050 and choose Create account. Use a unique lab password. Click New deployment, name it hello, select Web app and upload samples/hello.zip. Wait for the build, then click Open. The proxy runs on port 9000. Keep this terminal open.

If Docker CLI works but Python cannot connect on macOS, check the Docker Desktop context using `docker context ls`. With the local Desktop context selected, run the following in the same terminal before starting Python.

```bash
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
python app.py
```

If a port is busy, close the other local process using 5050 or 9000. If an image pull fails, check Docker Desktop, internet access and registry login. Open Logs for package errors. Delete a failed service and deploy the corrected ZIP again. Restarting an existing app reuses the old image.

## Files

- app.py contains the portal API, authentication, meter and independent proxy listener.
- runtime.py validates archives, generates the Dockerfile and controls Docker.
- schema.sql creates the SQLite tables automatically in instance/cloud.db.
- static and templates contain the dashboard. samples has source folders and upload-ready ZIPs.
- test_project.py provides both test modes. docs contains the report, diagram, screenshots, test record and demo instructions.

## Upload contract

Use app.py exporting a Flask object named app and requirements.txt at ZIP root. Keep the upload under 5 MiB, extracted contents under 20 MiB and entry count at most 250. Omit .env, Docker files, links and Git metadata. Use relative paths such as ./ and static/style.css in HTML so the proxy prefix survives. The simple proxy supports ordinary HTTP forms and query strings. It does not forward browser cookies, authorization, WebSockets or arbitrary response headers. Each app gets a unique local URL. Anyone with this URL on the host can use the app. The owner alone manages it through the portal. Never put sensitive information into the demo.

To repackage an edited example, run from the project root.

```bash
(cd samples/hello && zip -r ../hello.zip app.py requirements.txt)
```

Web mode runs 1–3 disposable replicas. Persistent mode mounts a dedicated Docker volume at /data for one replica. Ubuntu mode creates a non-root shell container. Only the trusted host operator should execute the Shell command. Do not give tenants Docker daemon access. Shell files outside volumes and running logs disappear on stop or restart. Delete permanently removes the app volume. Billing history remains.

## Shut down

Stop services in the portal before Ctrl+C. To remove lab resources use Delete for each service first. Closing the portal alone leaves Docker workloads running. Do not remove instance/cloud.db while services exist. The portal cannot recover ownership records from Docker. Shared base images and Docker build cache may remain after cleanup.

## Scope

Use only your own trusted sample code. Dependency installation executes code during builds. The local host, users with Docker access, build cache, browser origins and resource accounting are not hardened for public multi-tenant hosting. Do not expose ports or publish this service. No real payments. API keys are hashed. Environment values are stored unencrypted in local SQLite, so use nonsecret demo values only. Keep screenshots free of tokens.
