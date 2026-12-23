
from aiohttp import web
import asyncio
import os
import time
print("SMARTCLOUD BACKEND FILE LOADED", flush=True)
INSTANCE_ID = os.getenv("INSTANCE_ID", "server-1")
APP_VERSION = os.getenv("APP_VERSION", "v1")


async def home(request):
    return web.json_response({
        "message": "Welcome to SmartCloud",
        "instance": INSTANCE_ID,
        "version": APP_VERSION,
        "status": "running"
    })


async def health(request):
    return web.json_response({
        "instance": INSTANCE_ID,
        "status": "healthy"
    })


async def workload(request):
    start = time.perf_counter()

    duration = float(request.query.get("duration", "0.2"))
    duration = max(0.0, min(duration, 3.0))

    # Simulate asynchronous processing workload
    await asyncio.sleep(duration)

    latency = (time.perf_counter() - start) * 1000

    return web.json_response({
        "instance": INSTANCE_ID,
        "workload": "completed",
        "latency_ms": round(latency, 2)
    })


app = web.Application()

app.router.add_get("/", home)
app.router.add_get("/health", health)
app.router.add_get("/work", workload)


if __name__ == "__main__":
    web.run_app(app, host="0.0.0.0", port=8001)
