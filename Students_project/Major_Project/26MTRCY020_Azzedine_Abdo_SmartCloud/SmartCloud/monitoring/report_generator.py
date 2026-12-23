
import csv
import json
import logging
import math
import os
import tempfile
import threading

from datetime import datetime, timezone
from pathlib import Path


logger = logging.getLogger("SmartCloud.ReportGenerator")


class ReportGenerator:

    CSV_FIELDS = [
        "timestamp",
        "cpu_usage",
        "memory_usage",
        "active_instances",
        "healthy_instances",
        "requests",
        "latency_ms",
        "errors",
        "cost",
    ]

    def __init__(self, output_dir="data/reports"):

        self.output_dir = Path(
            output_dir
        ).expanduser().resolve()

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.lock = threading.RLock()

    # =====================================
    # VALIDATION HELPERS
    # =====================================

    @staticmethod
    def _number(value, default=0.0):

        if isinstance(value, bool):
            return default

        try:
            result = float(value)
        except (TypeError, ValueError, OverflowError):
            return default

        if not math.isfinite(result):
            return default

        return result

    @staticmethod
    def _get_value(item, *keys, default=None):

        for key in keys:

            if key in item and item[key] is not None:
                return item[key]

        return default

    @staticmethod
    def _timestamp(value):

        if isinstance(value, datetime):
            result = value

        elif isinstance(value, str):

            try:
                result = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )

            except ValueError:
                return None

        else:
            return None

        if result.tzinfo is None:
            result = result.replace(
                tzinfo=timezone.utc
            )

        return result

    @staticmethod
    def _json_safe(value):

        if isinstance(value, dict):

            return {
                str(key): ReportGenerator._json_safe(item)
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple)):

            return [
                ReportGenerator._json_safe(item)
                for item in value
            ]

        if isinstance(value, datetime):

            if value.tzinfo is None:
                value = value.replace(
                    tzinfo=timezone.utc
                )

            return value.isoformat()

        if isinstance(value, float):

            if not math.isfinite(value):
                return None

            return value

        if value is None or isinstance(
            value,
            (str, int, bool),
        ):
            return value

        return str(value)

    @staticmethod
    def _validate_snapshots(snapshots):

        if not isinstance(snapshots, (list, tuple)):
            raise ValueError(
                "snapshots must be a list or tuple"
            )

        valid = []

        for item in snapshots:

            if not isinstance(item, dict):
                continue

            valid.append(dict(item))

        return valid

    # =====================================
    # NORMALIZE SNAPSHOTS
    # =====================================

    @classmethod
    def _normalize_snapshot(cls, item):

        timestamp = cls._get_value(
            item,
            "timestamp",
            default=None,
        )

        cpu = cls._number(
            cls._get_value(
                item,
                "cpu_usage",
                "cpu_percent",
                "cpu",
            )
        )

        memory = cls._number(
            cls._get_value(
                item,
                "memory_usage",
                "memory_percent",
                "memory",
            )
        )

        active = cls._number(
            cls._get_value(
                item,
                "active_instances",
                "instances",
                "total_instances",
            )
        )

        healthy = cls._number(
            cls._get_value(
                item,
                "healthy_instances",
                "healthy",
            )
        )

        requests = cls._number(
            cls._get_value(
                item,
                "requests",
                "total_requests",
                "completed_requests",
            )
        )

        latency = cls._number(
            cls._get_value(
                item,
                "latency_ms",
                "average_latency_ms",
            )
        )

        errors = cls._number(
            cls._get_value(
                item,
                "errors",
                "failed_requests",
                "total_errors",
            )
        )

        cost = cls._number(
            cls._get_value(
                item,
                "cost",
                "total_cost",
            )
        )

        return {

            "timestamp": timestamp,

            "cpu_usage": max(
                0.0,
                min(100.0, cpu),
            ),

            "memory_usage": max(
                0.0,
                min(100.0, memory),
            ),

            "active_instances": max(
                0.0,
                active,
            ),

            "healthy_instances": max(
                0.0,
                healthy,
            ),

            "requests": max(
                0.0,
                requests,
            ),

            "latency_ms": max(
                0.0,
                latency,
            ),

            "errors": max(
                0.0,
                errors,
            ),

            "cost": max(
                0.0,
                cost,
            ),
        }

    # =====================================
    # SAFE FILE PATH
    # =====================================

    def _get_path(self, filename):

        if not isinstance(filename, str):
            raise ValueError(
                "Invalid filename"
            )

        if (
            not filename
            or filename in (".", "..")
            or "/" in filename
            or "\\" in filename
            or "\x00" in filename
        ):
            raise ValueError(
                "Invalid filename"
            )

        path = (
            self.output_dir / filename
        ).resolve()

        if path.parent != self.output_dir:
            raise ValueError(
                "File path is outside reports directory"
            )

        return path

    # =====================================
    # ATOMIC FILE WRITING
    # =====================================

    def _atomic_write(self, path, writer):

        temporary_path = None

        with self.lock:

            try:

                file_descriptor, temporary_path = (
                    tempfile.mkstemp(
                        prefix=".smartcloud_",
                        suffix=".tmp",
                        dir=str(self.output_dir),
                    )
                )

                with os.fdopen(
                    file_descriptor,
                    "w",
                    encoding="utf-8",
                    newline="",
                ) as file:

                    writer(file)

                    file.flush()

                    os.fsync(
                        file.fileno()
                    )

                os.replace(
                    temporary_path,
                    path,
                )

                logger.info(
                    "Report saved: %s",
                    path,
                )

                return True

            except Exception:

                logger.exception(
                    "Failed to save report: %s",
                    path,
                )

                if temporary_path:

                    try:
                        os.remove(
                            temporary_path
                        )
                    except OSError:
                        pass

                raise

    # =====================================
    # CREATE REPORT DATA
    # =====================================

    def _build_report(
        self,
        analytics_summary,
        snapshots,
        report_type="Performance Analytics",
        metadata=None,
    ):

        if not isinstance(analytics_summary, dict):
            raise ValueError(
                "analytics_summary must be a dictionary"
            )

        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError(
                "metadata must be a dictionary"
            )

        snapshots = self._validate_snapshots(
            snapshots
        )

        normalized = [
            self._normalize_snapshot(item)
            for item in snapshots
        ]

        return {

            "project": "SmartCloud",

            "report_type": str(report_type),

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "summary": self._json_safe(
                analytics_summary
            ),

            "metadata": self._json_safe(
                metadata or {}
            ),

            "statistics": {

                "total_samples": len(normalized),

                "first_sample": (
                    normalized[0]["timestamp"]
                    if normalized
                    else None
                ),

                "last_sample": (
                    normalized[-1]["timestamp"]
                    if normalized
                    else None
                ),

            },

            "samples": normalized,

        }

    # =====================================
    # GENERATE JSON REPORT
    # =====================================

    def generate_report(
        self,
        analytics_summary,
        snapshots,
        report_type="Performance Analytics",
        metadata=None,
    ):

        try:

            report = self._build_report(
                analytics_summary,
                snapshots,
                report_type,
                metadata,
            )

            timestamp = datetime.now(
                timezone.utc
            )

            filename = (
                "smartcloud_report_"
                + timestamp.strftime(
                    "%Y%m%d_%H%M%S_%f"
                )
                + ".json"
            )

            path = self._get_path(
                filename
            )

            def writer(file):

                json.dump(
                    report,
                    file,
                    indent=4,
                    ensure_ascii=False,
                    allow_nan=False,
                )

            self._atomic_write(
                path,
                writer,
            )

            return {

                "status": "success",

                "filename": filename,

                "path": str(path),

                "format": "json",

            }

        except (
            OSError,
            TypeError,
            ValueError,
        ):

            logger.exception(
                "Failed to generate JSON report"
            )

            return {
                "status": "error",
                "message": "Could not generate JSON report",
            }

    # =====================================
    # GENERATE CSV REPORT
    # =====================================

    def generate_csv_report(self, snapshots):

        try:

            snapshots = self._validate_snapshots(
                snapshots
            )

            if not snapshots:

                return {
                    "status": "error",
                    "message": "No analytics samples available",
                }

            normalized = [
                self._normalize_snapshot(item)
                for item in snapshots
            ]

            timestamp = datetime.now(
                timezone.utc
            )

            filename = (
                "smartcloud_analytics_"
                + timestamp.strftime(
                    "%Y%m%d_%H%M%S_%f"
                )
                + ".csv"
            )

            path = self._get_path(
                filename
            )

            def writer(file):

                csv_writer = csv.DictWriter(
                    file,
                    fieldnames=self.CSV_FIELDS,
                    extrasaction="ignore",
                )

                csv_writer.writeheader()

                csv_writer.writerows(
                    normalized
                )

            self._atomic_write(
                path,
                writer,
            )

            return {

                "status": "success",

                "filename": filename,

                "path": str(path),

                "format": "csv",

            }

        except (
            OSError,
            TypeError,
            ValueError,
        ):

            logger.exception(
                "Failed to generate CSV report"
            )

            return {
                "status": "error",
                "message": "Could not generate CSV report",
            }

    # =====================================
    # GENERATE SCALING REPORT
    # =====================================

    def generate_scaling_report(self, snapshots):

        try:

            snapshots = self._validate_snapshots(
                snapshots
            )

            if not snapshots:

                return {
                    "status": "error",
                    "message": "No scaling data available",
                }

            normalized = [
                self._normalize_snapshot(item)
                for item in snapshots
            ]

            instance_counts = [
                item["active_instances"]
                for item in normalized
            ]

            total_requests = sum(
                item["requests"]
                for item in normalized
            )

            summary = {

                "total_samples": len(normalized),

                "total_requests": total_requests,

                "maximum_instances": max(
                    instance_counts
                ),

                "minimum_instances": min(
                    instance_counts
                ),

                "average_instances": round(
                    sum(instance_counts)
                    / len(instance_counts),
                    2,
                ),

                "average_latency_ms": round(
                    sum(
                        item["latency_ms"]
                        for item in normalized
                    ) / len(normalized),
                    2,
                ),

            }

            return self.generate_report(
                summary,
                normalized,
                report_type="Auto Scaling Analytics",
            )

        except (TypeError, ValueError):

            logger.exception(
                "Failed to generate scaling report"
            )

            return {
                "status": "error",
                "message": "Could not generate scaling report",
            }

    # =====================================
    # GENERATE COST REPORT
    # =====================================

    def generate_cost_report(self, snapshots):

        try:

            snapshots = self._validate_snapshots(
                snapshots
            )

            if not snapshots:

                return {
                    "status": "error",
                    "message": "No cost data available",
                }

            normalized = [
                self._normalize_snapshot(item)
                for item in snapshots
            ]

            cost_values = [
                item["cost"]
                for item in normalized
            ]

            # CostManager snapshots may contain cumulative
            # total cost. Do not sum cumulative snapshots.

            latest_cost = cost_values[-1]

            first_cost = cost_values[0]

            cost_change = max(
                0.0,
                latest_cost - first_cost,
            )

            summary = {

                "total_cost": round(
                    latest_cost,
                    6,
                ),

                "first_recorded_cost": round(
                    first_cost,
                    6,
                ),

                "cost_change_during_period": round(
                    cost_change,
                    6,
                ),

                "average_cost_per_sample": round(
                    sum(cost_values) / len(cost_values),
                    6,
                ),

                "samples": len(normalized),

            }

            return self.generate_report(
                summary,
                normalized,
                report_type="Cloud Cost Analytics",
            )

        except (TypeError, ValueError):

            logger.exception(
                "Failed to generate cost report"
            )

            return {
                "status": "error",
                "message": "Could not generate cost report",
            }

    # =====================================
    # LIST REPORTS
    # =====================================

    def list_reports(self):

        reports = []

        try:

            with self.lock:

                for path in self.output_dir.iterdir():

                    if not path.is_file():
                        continue

                    if path.suffix.lower() not in (
                        ".json",
                        ".csv",
                    ):
                        continue

                    try:

                        stat = path.stat()

                        reports.append({

                            "filename": path.name,

                            "path": str(path),

                            "size_bytes": stat.st_size,

                            "modified_at": datetime.fromtimestamp(
                                stat.st_mtime,
                                tz=timezone.utc,
                            ).isoformat(),

                        })

                    except OSError:

                        logger.warning(
                            "Could not inspect report: %s",
                            path,
                        )

            reports.sort(
                key=lambda item: item["modified_at"],
                reverse=True,
            )

            return {

                "status": "success",

                "total_reports": len(reports),

                "reports": reports,

            }

        except OSError:

            logger.exception(
                "Could not list reports"
            )

            return {
                "status": "error",
                "message": "Could not list reports",
            }

    # =====================================
    # READ REPORT
    # =====================================

    def read_report(self, filename):

        try:

            if (
                not isinstance(filename, str)
                or not filename.endswith(".json")
            ):

                return {
                    "status": "error",
                    "message": "Invalid report filename",
                }

            path = self._get_path(
                filename
            )

            with self.lock:

                if not path.is_file():

                    return {
                        "status": "error",
                        "message": "Report not found",
                    }

                with open(
                    path,
                    "r",
                    encoding="utf-8",
                ) as file:

                    report = json.load(file)

            return {
                "status": "success",
                "report": report,
            }

        except (
            OSError,
            ValueError,
            json.JSONDecodeError,
        ):

            logger.exception(
                "Could not read report: %s",
                filename,
            )

            return {
                "status": "error",
                "message": "Could not read report",
            }
