# Project 4.1: Mini PaaS: Deploy Apps from a Web Portal

> **Module 4 — Cloud Service and Deployment Models**

**Level:** Intermediate | **Time:** 15 hours | **Stack:** Python Flask or FastAPI, Docker SDK for Python, SQLite

**Problem Statement**
Build a small **Platform-as-a-Service** in which a developer uploads application code (a zip containing a Python Flask app) and the platform builds, runs, scales and monitors it without the developer touching servers. Show the IaaS layer beneath it (containers standing in for VMs) and a SaaS app on top, to make the boundaries between the service models concrete.

**Features**
- Multi-tenant accounts with API keys.
- `deploy`: upload a zip; the platform generates a Dockerfile, builds an image, and runs a container on a free port.
- App management: start, stop, restart, view logs, set environment variables, and delete.
- Manual scaling (`scale app=3`) behind a simple round-robin proxy.
- Usage metering: container-hours and memory for each tenant, shown as a bill (pay-per-use).
- An "IaaS mode" that gives the tenant a raw container with a shell, to contrast it with PaaS.
- A sample SaaS app (for example a notes app) deployed on the platform.

**Requirements**
- Tenants cannot see or stop each other's apps.
- Each app has CPU and memory limits.
- A failed build returns readable build logs.
- Document the responsibility split: what the provider manages and what the tenant manages in IaaS, PaaS and SaaS.

**Steps**
1. Design the data model: tenant, app, deployment, instance, and usage record.
2. Build the REST API and a simple HTML portal.
3. Implement the build pipeline: unzip, template the Dockerfile, `docker build`, then `docker run`.
4. Add lifecycle operations and log streaming.
5. Add scaling and the round-robin reverse proxy.
6. Add metering and the billing page.
7. Deploy the sample SaaS app and record a demonstration.

**Deliverables:** Source code, the architecture diagram, the responsibility-matrix table, and a demonstration video or screenshots.

**Concepts:** [01 Service Models](../module_4/theory/01_cloud_service_models.md), [02 IaaS](../module_4/theory/02_iaas.md), [03 PaaS](../module_4/theory/03_paas.md), [04 SaaS](../module_4/theory/04_saas.md), [05 XaaS](../module_4/theory/05_xaas.md)
