
import asyncio
import aiohttp
import time
import statistics
import logging
import math

from datetime import datetime

from load_testing.config import LOAD_TEST_CONFIG


logger = logging.getLogger("SmartCloud.LoadTesting")


class LoadTestGenerator:

    MAX_STORED_RESULTS = 10000
    MAX_LATENCY_SAMPLES = 100000

    def __init__(self):

        self.config = LOAD_TEST_CONFIG

        self.running = False
        self.results = []
        self.current_test = None
        self.history = []

        self.lock = asyncio.Lock()
        self.stop_event = asyncio.Event()

        self.worker_tasks = set()

        self.current_stage = "idle"
        self.started_at = None

        self._run_task = None

        self._total_requests = 0
        self._successful_requests = 0
        self._failed_requests = 0
        self._latencies = []

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _finite_number(value, name):

        if isinstance(value, bool):
            raise ValueError(f"{name} must be numeric")

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be numeric")

        if not math.isfinite(number):
            raise ValueError(f"{name} must be finite")

        return number

    def _reset_statistics(self):

        self.results = []

        self._total_requests = 0
        self._successful_requests = 0
        self._failed_requests = 0
        self._latencies = []

    # =====================================
    # RECORD RESULT
    # =====================================

    def _record_result(self, result):

        self._total_requests += 1

        if result["success"]:
            self._successful_requests += 1
        else:
            self._failed_requests += 1

        self._latencies.append(
            result["latency_ms"]
        )

        if len(self._latencies) > self.MAX_LATENCY_SAMPLES:
            self._latencies.pop(0)

        self.results.append(result)

        if len(self.results) > self.MAX_STORED_RESULTS:
            self.results.pop(0)

    # =====================================
    # SEND REQUEST
    # =====================================

    async def _send_request(
        self,
        session,
        workload_duration,
    ):

        start = time.perf_counter()

        try:

            async with session.get(
                self.config["target_url"],
                params={
                    "duration": workload_duration
                },
            ) as response:

                await response.read()

                latency = (
                    time.perf_counter() - start
                ) * 1000

                return {
                    "success": 200 <= response.status < 400,
                    "status_code": response.status,
                    "latency_ms": round(latency, 2),
                    "stage": self.current_stage,
                    "timestamp": time.time(),
                }

        except asyncio.CancelledError:
            raise

        except Exception as error:

            latency = (
                time.perf_counter() - start
            ) * 1000

            return {
                "success": False,
                "status_code": None,
                "latency_ms": round(latency, 2),
                "stage": self.current_stage,
                "error": str(error),
                "timestamp": time.time(),
            }

    # =====================================
    # WORKER
    # =====================================

    async def _worker(
        self,
        session,
        workload_duration,
        semaphore,
    ):

        try:

            while not self.stop_event.is_set():

                async with semaphore:

                    if self.stop_event.is_set():
                        break

                    result = await self._send_request(
                        session,
                        workload_duration,
                    )

                    self._record_result(result)

        except asyncio.CancelledError:
            raise

        except Exception:

            logger.exception(
                "Load test worker error"
            )

    # =====================================
    # CREATE WORKERS
    # =====================================

    async def _start_workers(
        self,
        session,
        count,
        workload_duration,
        semaphore=None,
    ):

        count = max(0, int(count))

        if semaphore is None:

            semaphore = asyncio.Semaphore(
                max(1, count)
            )

        tasks = []

        for _ in range(count):

            if self.stop_event.is_set():
                break

            task = asyncio.create_task(
                self._worker(
                    session,
                    workload_duration,
                    semaphore,
                )
            )

            tasks.append(task)
            self.worker_tasks.add(task)

            task.add_done_callback(
                self.worker_tasks.discard
            )

        return tasks

    # =====================================
    # CANCEL WORKERS
    # =====================================

    async def _cancel_stage_workers(self, tasks):

        for task in tasks:

            if not task.done():
                task.cancel()

        if tasks:

            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

        for task in tasks:
            self.worker_tasks.discard(task)

    # =====================================
    # WAIT FOR STAGE
    # =====================================

    async def _wait_stage(self, duration):

        duration = max(0.0, float(duration))

        if duration <= 0:
            return

        try:

            await asyncio.wait_for(
                self.stop_event.wait(),
                timeout=duration,
            )

        except asyncio.TimeoutError:
            pass

    # =====================================
    # RUN TEST
    # =====================================

    async def run_test(
        self,
        pattern="steady",
        concurrency=10,
        duration=30,
        workload_duration=0.2,
        max_concurrency=None,
    ):

        if self.lock.locked():

            return {
                "status": "error",
                "message": "A load test is already running",
            }

        async with self.lock:

            if self.running:

                return {
                    "status": "error",
                    "message": "A load test is already running",
                }

            if not self.config.get("enabled", True):

                return {
                    "status": "error",
                    "message": "Load testing is disabled",
                }

            if pattern not in (
                "steady",
                "ramp",
                "spike",
            ):

                return {
                    "status": "error",
                    "message": "Invalid load pattern",
                }

            try:

                configured_max = int(
                    self.config["max_concurrency"]
                )

                if configured_max < 1:
                    raise ValueError()

                concurrency = int(
                    self._finite_number(
                        concurrency,
                        "concurrency",
                    )
                )

                concurrency = max(
                    1,
                    min(concurrency, configured_max),
                )

                maximum = (
                    concurrency
                    if max_concurrency is None
                    else int(
                        self._finite_number(
                            max_concurrency,
                            "max_concurrency",
                        )
                    )
                )

                maximum = max(
                    concurrency,
                    min(maximum, configured_max),
                )

                duration = int(
                    self._finite_number(
                        duration,
                        "duration",
                    )
                )

                max_duration = int(
                    self.config.get(
                        "max_test_duration",
                        3600,
                    )
                )

                duration = max(
                    1,
                    min(duration, max_duration),
                )

                workload_duration = self._finite_number(
                    workload_duration,
                    "workload_duration",
                )

                workload_duration = max(
                    0.0,
                    min(workload_duration, 3.0),
                )

                request_timeout = self._finite_number(
                    self.config["request_timeout"],
                    "request_timeout",
                )

                if request_timeout <= 0:
                    raise ValueError()

            except (TypeError, ValueError, KeyError):

                return {
                    "status": "error",
                    "message": "Invalid load testing parameters",
                }

            self.running = True
            self._reset_statistics()

            self.worker_tasks.clear()
            self.stop_event.clear()

            self.current_stage = "starting"

            self.started_at = datetime.now().astimezone().isoformat()

            self._run_task = asyncio.current_task()

            start_time = time.perf_counter()

            timeout = aiohttp.ClientTimeout(
                total=request_timeout,
            )

            connector = aiohttp.TCPConnector(
                limit=maximum,
                limit_per_host=maximum,
            )

            cancelled = False
            execution_error = None
            summary = None

            try:

                async with aiohttp.ClientSession(
                    timeout=timeout,
                    connector=connector,
                ) as session:

                    if pattern == "steady":

                        await self._run_steady(
                            session,
                            concurrency,
                            duration,
                            workload_duration,
                        )

                    elif pattern == "ramp":

                        await self._run_ramp(
                            session,
                            concurrency,
                            maximum,
                            duration,
                            workload_duration,
                        )

                    elif pattern == "spike":

                        await self._run_spike(
                            session,
                            concurrency,
                            maximum,
                            duration,
                            workload_duration,
                        )

            except asyncio.CancelledError:

                cancelled = True

                logger.warning(
                    "Load test was cancelled"
                )

                raise

            except Exception as error:

                execution_error = str(error)

                logger.exception(
                    "Load test execution failed"
                )

            finally:

                self.stop_event.set()

                self.current_stage = "stopping"

                remaining_tasks = list(
                    self.worker_tasks
                )

                await self._cancel_stage_workers(
                    remaining_tasks
                )

                self.worker_tasks.clear()

                elapsed = (
                    time.perf_counter() - start_time
                )

                summary = self._build_summary(
                    pattern,
                    concurrency,
                    maximum,
                    duration,
                    elapsed,
                    self.started_at,
                )

                summary["cancelled"] = cancelled

                if execution_error:
                    summary["error"] = execution_error

                self.current_test = summary

                self.history.append(summary)
                self.history = self.history[-50:]

                self.running = False
                self.current_stage = "idle"

                self._run_task = None

            if execution_error:

                return {
                    "status": "error",
                    "message": execution_error,
                    "summary": summary,
                }

            return {
                "status": "success",
                "summary": summary,
                "results": self.results[-1000:],
            }

    # =====================================
    # STEADY PATTERN
    # =====================================

    async def _run_steady(
        self,
        session,
        concurrency,
        duration,
        workload_duration,
    ):

        self.current_stage = "steady"

        semaphore = asyncio.Semaphore(concurrency)

        tasks = await self._start_workers(
            session,
            concurrency,
            workload_duration,
            semaphore,
        )

        try:

            await self._wait_stage(duration)

        finally:

            await self._cancel_stage_workers(tasks)

    # =====================================
    # RAMP PATTERN
    # =====================================

    async def _run_ramp(
        self,
        session,
        initial,
        maximum,
        duration,
        workload_duration,
    ):

        self.current_stage = "ramp"

        started = time.perf_counter()

        tasks = []

        semaphore = asyncio.Semaphore(maximum)

        interval = max(
            0.1,
            float(
                self.config.get(
                    "ramp_interval",
                    0.5,
                )
            ),
        )

        try:

            while not self.stop_event.is_set():

                elapsed = (
                    time.perf_counter() - started
                )

                if elapsed >= duration:
                    break

                progress = min(
                    elapsed / duration,
                    1.0,
                )

                target = int(
                    initial
                    + (maximum - initial) * progress
                )

                while len(tasks) < target:

                    if self.stop_event.is_set():
                        break

                    new_tasks = await self._start_workers(
                        session,
                        1,
                        workload_duration,
                        semaphore,
                    )

                    if not new_tasks:
                        break

                    tasks.extend(new_tasks)

                remaining = duration - (
                    time.perf_counter() - started
                )

                await self._wait_stage(
                    min(interval, max(0.0, remaining))
                )

        finally:

            await self._cancel_stage_workers(tasks)

    # =====================================
    # SPIKE PATTERN
    # =====================================

    async def _run_spike(
        self,
        session,
        initial,
        maximum,
        duration,
        workload_duration,
    ):

        normal_duration = duration / 3
        spike_duration = duration / 3
        recovery_duration = duration - (
            normal_duration + spike_duration
        )

        stages = [
            ("normal", initial, normal_duration),
            ("spike", maximum, spike_duration),
            ("recovery", initial, recovery_duration),
        ]

        for stage_name, concurrency, stage_duration in stages:

            if self.stop_event.is_set():
                break

            self.current_stage = stage_name

            semaphore = asyncio.Semaphore(
                concurrency
            )

            tasks = await self._start_workers(
                session,
                concurrency,
                workload_duration,
                semaphore,
            )

            try:

                await self._wait_stage(
                    stage_duration
                )

            finally:

                await self._cancel_stage_workers(
                    tasks
                )

    # =====================================
    # BUILD SUMMARY
    # =====================================

    def _build_summary(
        self,
        pattern,
        initial,
        maximum,
        requested_duration,
        elapsed,
        started_at,
    ):

        total = self._total_requests
        successful = self._successful_requests
        failed = self._failed_requests

        latencies = self._latencies

        avg_latency = (
            statistics.mean(latencies)
            if latencies else 0
        )

        if latencies:

            sorted_latencies = sorted(latencies)

            p95_index = max(
                0,
                math.ceil(len(sorted_latencies) * 0.95) - 1,
            )

            p95_latency = sorted_latencies[p95_index]

        else:

            p95_latency = 0

        return {

            "pattern": pattern,

            "initial_concurrency": initial,

            "max_concurrency": maximum,

            "requested_duration": requested_duration,

            "actual_duration": round(
                elapsed,
                2,
            ),

            "started_at": started_at,

            "total_requests": total,

            "successful_requests": successful,

            "failed_requests": failed,

            "error_rate": round(
                failed / total * 100
                if total else 0,
                2,
            ),

            "requests_per_second": round(
                total / elapsed
                if elapsed else 0,
                2,
            ),

            "average_latency_ms": round(
                avg_latency,
                2,
            ),

            "p95_latency_ms": round(
                p95_latency,
                2,
            ),
        }

    # =====================================
    # EXTERNAL STOP
    # =====================================

    async def stop_test(self):

        if not self.running:

            return {
                "status": "error",
                "message": "No load test is currently running",
            }

        self.stop_event.set()

        return {
            "status": "success",
            "message": "Load test stop requested",
        }

    # =====================================
    # STATUS
    # =====================================

    def get_status(self):

        return {

            "running": self.running,

            "stage": self.current_stage,

            "started_at": self.started_at,

            "current_test": self.current_test,

            "history": self.history[-20:],

            "requests_completed": self._total_requests,

            "successful_requests": self._successful_requests,

            "failed_requests": self._failed_requests,

            "error_rate": round(
                self._failed_requests / self._total_requests * 100,
                2,
            ) if self._total_requests else 0,

        }
