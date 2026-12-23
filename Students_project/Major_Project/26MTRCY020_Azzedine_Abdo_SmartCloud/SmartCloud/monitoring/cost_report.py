
import csv
import json
import logging
import os
from datetime import datetime

logger = logging.getLogger("SmartCloud.CostReport")


class CostReport:

    def __init__(self, output_dir="data/reports"):

        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    # =====================================
    # GENERATE COST REPORT
    # =====================================

    def generate_report(
        self,
        cost_data,
        budget_data=None,
        bursting_data=None
    ):

        if not isinstance(cost_data, dict):
            raise ValueError("cost_data must be a dictionary")

        budget_data = budget_data or {}
        bursting_data = bursting_data or {}

        report = {
            "report_type": "SmartCloud Cost Report",
            "generated_at": datetime.now().isoformat(),
            "currency": cost_data.get("currency", "USD"),
            "costs": cost_data,
            "budget": budget_data,
            "cloud_bursting": bursting_data
        }

        filename = (
            "cost_report_"
            + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            + ".json"
        )

        filepath = os.path.join(
            self.output_dir,
            filename
        )

        with open(filepath, "w", encoding="utf-8") as file:
            json.dump(
                report,
                file,
                indent=4,
                ensure_ascii=False,
                default=str
            )

        logger.info("Cost report generated: %s", filepath)

        return {
            "status": "success",
            "filename": filename,
            "filepath": filepath,
            "report": report
        }

    # =====================================
    # GENERATE CSV REPORT
    # =====================================

    def generate_csv(self, cost_history):

        if not isinstance(cost_history, list):
            raise ValueError("cost_history must be a list")

        filename = (
            "cost_history_"
            + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            + ".csv"
        )

        filepath = os.path.join(
            self.output_dir,
            filename
        )

        fields = [
            "timestamp",
            "private_cost",
            "public_cost",
            "total_cost",
            "currency"
        ]

        with open(
            filepath,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=fields,
                extrasaction="ignore"
            )

            writer.writeheader()

            for record in cost_history:

                if not isinstance(record, dict):
                    continue

                writer.writerow({
                    "timestamp": record.get("timestamp", ""),
                    "private_cost": record.get("private_cost", 0),
                    "public_cost": record.get("public_cost", 0),
                    "total_cost": record.get("total_cost", 0),
                    "currency": record.get("currency", "USD")
                })

        logger.info("CSV cost report generated: %s", filepath)

        return {
            "status": "success",
            "filename": filename,
            "filepath": filepath
        }

    # =====================================
    # LIST REPORTS
    # =====================================

    def list_reports(self):

        reports = []

        for filename in sorted(
            os.listdir(self.output_dir),
            reverse=True
        ):

            if not filename.endswith((".json", ".csv")):
                continue

            filepath = os.path.join(
                self.output_dir,
                filename
            )

            reports.append({
                "filename": filename,
                "size_bytes": os.path.getsize(filepath),
                "created_at": datetime.fromtimestamp(
                    os.path.getmtime(filepath)
                ).isoformat()
            })

        return {
            "status": "success",
            "total": len(reports),
            "reports": reports
        }

    # =====================================
    # READ REPORT
    # =====================================

    def read_report(self, filename):

        if not isinstance(filename, str):
            raise ValueError("Invalid filename")

        if (
            os.path.basename(filename) != filename
            or not filename.endswith(".json")
        ):
            raise ValueError("Invalid report filename")

        filepath = os.path.join(
            self.output_dir,
            filename
        )

        if not os.path.isfile(filepath):
            return None

        with open(filepath, "r", encoding="utf-8") as file:
            return json.load(file)
