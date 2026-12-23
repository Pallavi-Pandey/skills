
import logging
import platform
import time

from datetime import datetime, timezone

import psutil


logger = logging.getLogger("SmartCloud.SystemMonitor")


class SystemMonitor:

    def __init__(self):

        self.started_at = time.monotonic()

        self.last_network = self._get_network_counters()

        self.last_network_time = time.monotonic()

        # Prime CPU measurement.
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            logger.exception(
                "Failed to initialize CPU monitoring"
            )

    # =====================================
    # SAFE SYSTEM HELPERS
    # =====================================

    @staticmethod
    def _get_network_counters():

        try:

            return psutil.net_io_counters()

        except (OSError, RuntimeError):

            logger.exception(
                "Unable to read network counters"
            )

            return None

    @staticmethod
    def _safe_cpu_frequency():

        try:

            frequency = psutil.cpu_freq()

            if frequency is None:
                return None

            return round(
                frequency.current,
                2,
            )

        except (OSError, RuntimeError, AttributeError):

            logger.warning(
                "CPU frequency information unavailable"
            )

            return None

    @staticmethod
    def _safe_load_average():

        if not hasattr(psutil, "getloadavg"):
            return None

        try:

            values = psutil.getloadavg()

            return [
                round(value, 2)
                for value in values
            ]

        except (OSError, RuntimeError):

            return None

    @staticmethod
    def _to_mb(value):

        return round(
            value / (1024 * 1024),
            2,
        )

    @staticmethod
    def _to_gb(value):

        return round(
            value / (1024 ** 3),
            2,
        )

    # =====================================
    # CPU INFORMATION
    # =====================================

    def get_cpu_info(self):

        try:

            usage = psutil.cpu_percent(
                interval=None
            )

            logical_cores = psutil.cpu_count(
                logical=True
            )

            physical_cores = psutil.cpu_count(
                logical=False
            )

            return {

                "usage_percent": round(
                    usage,
                    2,
                ),

                "logical_cores": logical_cores,

                "physical_cores": physical_cores,

                "frequency_mhz": (
                    self._safe_cpu_frequency()
                ),

                "load_average": (
                    self._safe_load_average()
                ),

            }

        except Exception:

            logger.exception(
                "Failed to collect CPU information"
            )

            return {

                "usage_percent": 0.0,

                "logical_cores": None,

                "physical_cores": None,

                "frequency_mhz": None,

                "load_average": None,

            }

    # =====================================
    # MEMORY INFORMATION
    # =====================================

    def get_memory_info(self):

        try:

            memory = psutil.virtual_memory()

            swap = psutil.swap_memory()

            return {

                "total_mb": self._to_mb(
                    memory.total
                ),

                "used_mb": self._to_mb(
                    memory.used
                ),

                "available_mb": self._to_mb(
                    memory.available
                ),

                "usage_percent": round(
                    memory.percent,
                    2,
                ),

                "swap_total_mb": self._to_mb(
                    swap.total
                ),

                "swap_used_mb": self._to_mb(
                    swap.used
                ),

                "swap_percent": round(
                    swap.percent,
                    2,
                ),

            }

        except Exception:

            logger.exception(
                "Failed to collect memory information"
            )

            return {

                "total_mb": 0.0,

                "used_mb": 0.0,

                "available_mb": 0.0,

                "usage_percent": 0.0,

                "swap_total_mb": 0.0,

                "swap_used_mb": 0.0,

                "swap_percent": 0.0,

            }

    # =====================================
    # DISK INFORMATION
    # =====================================

    def get_disk_info(self):

        partitions = []

        try:

            system_partitions = psutil.disk_partitions(
                all=False
            )

        except Exception:

            logger.exception(
                "Failed to retrieve disk partitions"
            )

            return partitions

        for partition in system_partitions:

            try:

                usage = psutil.disk_usage(
                    partition.mountpoint
                )

                partitions.append({

                    "device": partition.device,

                    "mountpoint": partition.mountpoint,

                    "filesystem": partition.fstype,

                    "total_gb": self._to_gb(
                        usage.total
                    ),

                    "used_gb": self._to_gb(
                        usage.used
                    ),

                    "free_gb": self._to_gb(
                        usage.free
                    ),

                    "usage_percent": round(
                        usage.percent,
                        2,
                    ),

                })

            except (
                PermissionError,
                OSError,
                RuntimeError,
            ):

                logger.debug(
                    "Skipping inaccessible disk: %s",
                    partition.mountpoint,
                )

                continue

        return partitions

    # =====================================
    # NETWORK INFORMATION
    # =====================================

    def get_network_info(self):

        current = self._get_network_counters()

        current_time = time.monotonic()

        if current is None:

            return {

                "bytes_sent": 0,

                "bytes_received": 0,

                "packets_sent": 0,

                "packets_received": 0,

                "bytes_sent_per_second": 0.0,

                "bytes_received_per_second": 0.0,

                "errors_in": 0,

                "errors_out": 0,

                "drops_in": 0,

                "drops_out": 0,

            }

        sent_rate = 0.0
        received_rate = 0.0

        if self.last_network is not None:

            elapsed = max(
                current_time - self.last_network_time,
                0.001,
            )

            sent_difference = (
                current.bytes_sent
                - self.last_network.bytes_sent
            )

            received_difference = (
                current.bytes_recv
                - self.last_network.bytes_recv
            )

            # Counter reset or interface replacement.
            if sent_difference >= 0:

                sent_rate = (
                    sent_difference / elapsed
                )

            if received_difference >= 0:

                received_rate = (
                    received_difference / elapsed
                )

        self.last_network = current

        self.last_network_time = current_time

        return {

            "bytes_sent": current.bytes_sent,

            "bytes_received": current.bytes_recv,

            "packets_sent": current.packets_sent,

            "packets_received": current.packets_recv,

            "bytes_sent_per_second": round(
                sent_rate,
                2,
            ),

            "bytes_received_per_second": round(
                received_rate,
                2,
            ),

            "errors_in": current.errin,

            "errors_out": current.errout,

            "drops_in": current.dropin,

            "drops_out": current.dropout,

        }

    # =====================================
    # SYSTEM INFORMATION
    # =====================================

    def get_system_info(self):

        try:

            boot_time = psutil.boot_time()

            uptime = max(
                time.time() - boot_time,
                0.0,
            )

            boot_datetime = datetime.fromtimestamp(
                boot_time,
                tz=timezone.utc,
            )

            return {

                "hostname": platform.node(),

                "platform": platform.system(),

                "platform_release": platform.release(),

                "architecture": platform.machine(),

                "processor": platform.processor(),

                "python_version": platform.python_version(),

                "boot_time": boot_datetime.isoformat(),

                "uptime_seconds": round(
                    uptime,
                    2,
                ),

            }

        except Exception:

            logger.exception(
                "Failed to collect system information"
            )

            return {

                "hostname": platform.node(),

                "platform": platform.system(),

                "platform_release": platform.release(),

                "architecture": platform.machine(),

                "processor": platform.processor(),

                "python_version": platform.python_version(),

                "boot_time": None,

                "uptime_seconds": 0.0,

            }

    # =====================================
    # COMPLETE SYSTEM STATUS
    # =====================================

    def get_status(self):

        return {

            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "system": self.get_system_info(),

            "cpu": self.get_cpu_info(),

            "memory": self.get_memory_info(),

            "disk": self.get_disk_info(),

            "network": self.get_network_info(),

        }

    # =====================================
    # RESET NETWORK BASELINE
    # =====================================

    def reset_network_baseline(self):

        self.last_network = self._get_network_counters()

        self.last_network_time = time.monotonic()

        return {
            "status": "success",
            "message": "Network baseline reset",
        }

    # =====================================
    # GET MONITOR STATUS
    # =====================================

    def get_monitor_status(self):

        return {

            "status": "running",

            "uptime_seconds": round(
                time.monotonic() - self.started_at,
                2,
            ),

            "network_baseline_available": (
                self.last_network is not None
            ),

        }
