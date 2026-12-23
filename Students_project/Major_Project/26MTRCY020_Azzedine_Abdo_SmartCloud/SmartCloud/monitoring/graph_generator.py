
import logging
import math
import re
import threading

from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates


logger = logging.getLogger("SmartCloud.GraphGenerator")


class GraphGenerator:

    def __init__(self, output_dir="data/graphs"):

        self.output_dir = Path(
            output_dir
        ).expanduser().resolve()

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.lock = threading.RLock()

    # =====================================
    # VALUE HELPERS
    # =====================================

    @staticmethod
    def _get_value(item, *keys, default=None):

        for key in keys:

            if key in item and item[key] is not None:
                return item[key]

        return default

    @staticmethod
    def _number(value, default=0.0):

        if isinstance(value, bool):
            return default

        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return default

        if not math.isfinite(number):
            return default

        return number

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

    # =====================================
    # VALIDATE SNAPSHOTS
    # =====================================

    @classmethod
    def _prepare_snapshots(cls, snapshots):

        if not isinstance(snapshots, (list, tuple)):
            logger.warning(
                "Snapshots must be a list or tuple"
            )
            return []

        valid = []

        for item in snapshots:

            if not isinstance(item, dict):
                continue

            timestamp = cls._timestamp(
                item.get("timestamp")
            )

            if timestamp is None:

                logger.warning(
                    "Skipping snapshot with invalid timestamp"
                )

                continue

            # AnalyticsEngine and SnapshotCollector
            # use different aliases for some metrics.

            latency = cls._number(
                cls._get_value(
                    item,
                    "latency_ms",
                    "average_latency_ms",
                    "average_response_time",
                )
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

            requests = cls._number(
                cls._get_value(
                    item,
                    "requests",
                    "total_requests",
                    "completed_requests",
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

            cost = cls._number(
                cls._get_value(
                    item,
                    "cost",
                    "total_cost",
                )
            )

            valid.append({

                **item,

                "_datetime": timestamp,

                "_latency_ms": max(0.0, latency),

                "_cpu": max(0.0, min(100.0, cpu)),

                "_memory": max(
                    0.0,
                    min(100.0, memory),
                ),

                "_requests": max(0.0, requests),

                "_errors": max(0.0, errors),

                "_active_instances": max(
                    0.0,
                    active,
                ),

                "_healthy_instances": max(
                    0.0,
                    healthy,
                ),

                "_cost": max(0.0, cost),

            })

        valid.sort(
            key=lambda item: item["_datetime"]
        )

        return valid

    # =====================================
    # SAVE GRAPH
    # =====================================

    def _save_graph(self, fig, filename):

        if not isinstance(filename, str):
            plt.close(fig)
            raise ValueError(
                "Invalid graph filename"
            )

        if not re.fullmatch(
            r"[a-zA-Z0-9_-]+\.png",
            filename,
        ):

            plt.close(fig)

            raise ValueError(
                "Invalid graph filename"
            )

        path = (
            self.output_dir / filename
        ).resolve()

        if path.parent != self.output_dir:

            plt.close(fig)

            raise ValueError(
                "Graph path is outside output directory"
            )

        try:

            with self.lock:

                fig.savefig(
                    path,
                    dpi=160,
                    bbox_inches="tight",
                    format="png",
                )

            logger.info(
                "Graph generated: %s",
                path,
            )

            return str(path)

        except Exception:

            logger.exception(
                "Failed to generate graph: %s",
                filename,
            )

            raise

        finally:

            plt.close(fig)

    # =====================================
    # CREATE TIME AXIS
    # =====================================

    @staticmethod
    def _format_time_axis(ax):

        ax.xaxis.set_major_formatter(
            mdates.DateFormatter(
                "%H:%M:%S"
            )
        )

        ax.tick_params(
            axis="x",
            rotation=30,
        )

        ax.grid(
            True,
            alpha=0.3,
        )

    # =====================================
    # PERFORMANCE GRAPH
    # =====================================

    def generate_performance_graph(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:
            return None

        timestamps = [
            item["_datetime"]
            for item in data
        ]

        latency = [
            item["_latency_ms"]
            for item in data
        ]

        cpu = [
            item["_cpu"]
            for item in data
        ]

        memory = [
            item["_memory"]
            for item in data
        ]

        fig, axes = plt.subplots(
            3,
            1,
            figsize=(13, 10),
        )

        try:

            axes[0].plot(
                timestamps,
                latency,
                marker="o",
                label="Latency",
            )

            axes[0].set_title(
                "SmartCloud Response Latency"
            )

            axes[0].set_ylabel(
                "Latency (ms)"
            )

            axes[0].legend()

            axes[1].plot(
                timestamps,
                cpu,
                marker="o",
                label="CPU",
            )

            axes[1].set_title(
                "CPU Utilization"
            )

            axes[1].set_ylabel(
                "CPU (%)"
            )

            axes[1].set_ylim(
                0,
                100,
            )

            axes[1].legend()

            axes[2].plot(
                timestamps,
                memory,
                marker="o",
                label="Memory",
            )

            axes[2].set_title(
                "Memory Utilization"
            )

            axes[2].set_ylabel(
                "Memory (%)"
            )

            axes[2].set_ylim(
                0,
                100,
            )

            axes[2].set_xlabel(
                "Time"
            )

            axes[2].legend()

            for ax in axes:
                self._format_time_axis(ax)

            fig.tight_layout()

            return self._save_graph(
                fig,
                "performance.png",
            )

        except Exception:

            plt.close(fig)
            raise

    # =====================================
    # LOAD VS INSTANCES
    # =====================================

    def generate_scaling_graph(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:
            return None

        timestamps = [
            item["_datetime"]
            for item in data
        ]

        requests = [
            item["_requests"]
            for item in data
        ]

        instances = [
            item["_active_instances"]
            for item in data
        ]

        fig, ax1 = plt.subplots(
            figsize=(13, 6)
        )

        try:

            line1 = ax1.plot(
                timestamps,
                requests,
                marker="o",
                label="Requests",
            )

            ax1.set_ylabel(
                "Requests"
            )

            ax1.set_xlabel(
                "Time"
            )

            ax2 = ax1.twinx()

            line2 = ax2.plot(
                timestamps,
                instances,
                marker="s",
                linestyle="--",
                label="Active Instances",
            )

            ax2.set_ylabel(
                "Active Instances"
            )

            lines = line1 + line2

            ax1.legend(
                lines,
                [
                    line.get_label()
                    for line in lines
                ],
                loc="upper left",
            )

            self._format_time_axis(
                ax1
            )

            ax1.set_title(
                "Load vs Instance Count"
            )

            fig.tight_layout()

            return self._save_graph(
                fig,
                "scaling.png",
            )

        except Exception:

            plt.close(fig)
            raise

    # =====================================
    # LOAD VS LATENCY GRAPH
    # =====================================

    def generate_load_latency_graph(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:
            return None

        timestamps = [
            item["_datetime"]
            for item in data
        ]

        requests = [
            item["_requests"]
            for item in data
        ]

        latency = [
            item["_latency_ms"]
            for item in data
        ]

        fig, ax1 = plt.subplots(
            figsize=(13, 6)
        )

        try:

            line1 = ax1.plot(
                timestamps,
                requests,
                marker="o",
                label="Requests",
            )

            ax1.set_ylabel(
                "Requests"
            )

            ax1.set_xlabel(
                "Time"
            )

            ax2 = ax1.twinx()

            line2 = ax2.plot(
                timestamps,
                latency,
                marker="s",
                linestyle="--",
                label="Latency",
            )

            ax2.set_ylabel(
                "Latency (ms)"
            )

            lines = line1 + line2

            ax1.legend(
                lines,
                [
                    line.get_label()
                    for line in lines
                ],
                loc="upper left",
            )

            ax1.set_title(
                "Load vs Response Latency"
            )

            self._format_time_axis(
                ax1
            )

            fig.tight_layout()

            return self._save_graph(
                fig,
                "load_latency.png",
            )

        except Exception:

            plt.close(fig)
            raise

    # =====================================
    # COST GRAPH
    # =====================================

    def generate_cost_graph(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:
            return None

        timestamps = [
            item["_datetime"]
            for item in data
        ]

        costs = [
            item["_cost"]
            for item in data
        ]

        fig, ax = plt.subplots(
            figsize=(13, 6)
        )

        try:

            ax.plot(
                timestamps,
                costs,
                marker="o",
                label="Cost",
            )

            ax.set_title(
                "SmartCloud Cost Monitoring"
            )

            ax.set_ylabel(
                "Cost"
            )

            ax.set_xlabel(
                "Time"
            )

            ax.legend()

            self._format_time_axis(
                ax
            )

            fig.tight_layout()

            return self._save_graph(
                fig,
                "cost.png",
            )

        except Exception:

            plt.close(fig)
            raise

    # =====================================
    # ERROR GRAPH
    # =====================================

    def generate_error_graph(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:
            return None

        timestamps = [
            item["_datetime"]
            for item in data
        ]

        errors = [
            item["_errors"]
            for item in data
        ]

        requests = [
            item["_requests"]
            for item in data
        ]

        error_rates = [

            (
                error / request * 100
                if request > 0
                else 0
            )

            for error, request in zip(
                errors,
                requests,
            )
        ]

        fig, axes = plt.subplots(
            2,
            1,
            figsize=(13, 8),
        )

        try:

            axes[0].plot(
                timestamps,
                errors,
                marker="o",
            )

            axes[0].set_title(
                "Request Errors"
            )

            axes[0].set_ylabel(
                "Errors"
            )

            axes[1].plot(
                timestamps,
                error_rates,
                marker="s",
            )

            axes[1].set_title(
                "Request Error Rate"
            )

            axes[1].set_ylabel(
                "Error Rate (%)"
            )

            axes[1].set_xlabel(
                "Time"
            )

            for ax in axes:
                self._format_time_axis(ax)

            fig.tight_layout()

            return self._save_graph(
                fig,
                "errors.png",
            )

        except Exception:

            plt.close(fig)
            raise

    # =====================================
    # INSTANCE HEALTH GRAPH
    # =====================================

    def generate_instance_health_graph(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:
            return None

        timestamps = [
            item["_datetime"]
            for item in data
        ]

        active = [
            item["_active_instances"]
            for item in data
        ]

        healthy = [
            item["_healthy_instances"]
            for item in data
        ]

        fig, ax = plt.subplots(
            figsize=(13, 6)
        )

        try:

            ax.plot(
                timestamps,
                active,
                marker="o",
                label="Active Instances",
            )

            ax.plot(
                timestamps,
                healthy,
                marker="s",
                label="Healthy Instances",
            )

            ax.set_title(
                "SmartCloud Instance Health"
            )

            ax.set_ylabel(
                "Instance Count"
            )

            ax.set_xlabel(
                "Time"
            )

            ax.legend()

            self._format_time_axis(
                ax
            )

            fig.tight_layout()

            return self._save_graph(
                fig,
                "instance_health.png",
            )

        except Exception:

            plt.close(fig)
            raise

    # =====================================
    # GENERATE ALL GRAPHS
    # =====================================

    def generate_all(self, snapshots):

        data = self._prepare_snapshots(
            snapshots
        )

        if not data:

            return {
                "status": "empty",
                "message": "No analytics data available",
                "graphs": {},
            }

        generators = {

            "performance": self.generate_performance_graph,

            "scaling": self.generate_scaling_graph,

            "load_latency": self.generate_load_latency_graph,

            "cost": self.generate_cost_graph,

            "errors": self.generate_error_graph,

            "instance_health": self.generate_instance_health_graph,

        }

        graphs = {}
        errors = {}

        for name, generator in generators.items():

            try:

                graphs[name] = generator(data)

            except Exception as exc:

                logger.exception(
                    "Failed to generate %s graph",
                    name,
                )

                graphs[name] = None
                errors[name] = str(exc)

        successful = sum(
            1
            for path in graphs.values()
            if path is not None
        )

        return {

            "status": (
                "success"
                if successful == len(generators)
                else "partial"
                if successful > 0
                else "error"
            ),

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "successful_graphs": successful,

            "failed_graphs": len(errors),

            "errors": errors,

            "graphs": graphs,

        }
