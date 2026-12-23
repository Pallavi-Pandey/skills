
import json
import os
import re
import tempfile

from datetime import datetime, timezone


class CostReport:

    REPORT_PATTERN = re.compile(
        r"cost_report_[0-9]{8}_[0-9]{6}_[0-9]{6}\.json"
    )

    MAX_REPORT_SIZE = 20 * 1024 * 1024

    def __init__(self, output_dir="data/reports"):

        if (
            not isinstance(output_dir, str)
            or not output_dir.strip()
        ):
            raise ValueError(
                "Output directory must be a valid path"
            )

        self.output_dir = os.path.abspath(
            output_dir
        )

        os.makedirs(
            self.output_dir,
            exist_ok=True,
        )

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_section(data, name):

        if data is None:
            return {}

        if not isinstance(data, dict):
            raise ValueError(
                f"{name} must be a dictionary"
            )

        return data

    @staticmethod
    def _validate_json_data(data):

        try:

            serialized = json.dumps(
                data,
                ensure_ascii=False,
                allow_nan=False,
                default=str,
            )

            return json.loads(serialized)

        except (
            TypeError,
            ValueError,
            OverflowError,
            RecursionError,
        ) as error:

            raise ValueError(
                f"Report contains invalid data: {error}"
            ) from error

    @staticmethod
    def _timestamp():

        return datetime.now(
            timezone.utc
        )

    # =====================================
    # GENERATE REPORT
    # =====================================

    def generate_report(
        self,
        cost_data,
        budget_data=None,
        bursting_data=None,
    ):

        temp_path = None

        try:

            cost_data = self._validate_section(
                cost_data,
                "Cost data",
            )

            budget_data = self._validate_section(
                budget_data,
                "Budget data",
            )

            bursting_data = self._validate_section(
                bursting_data,
                "Cloud bursting data",
            )

            timestamp = self._timestamp()

            generated_at = timestamp.isoformat()

            report = {
                "project": "SmartCloud",
                "report_type": "Cloud Cost Report",
                "schema_version": 1,
                "generated_at": generated_at,
                "cost": cost_data,
                "budget": budget_data,
                "cloud_bursting": bursting_data,
            }

            report = self._validate_json_data(
                report
            )

            filename = (
                "cost_report_"
                + timestamp.strftime("%Y%m%d_%H%M%S_%f")
                + ".json"
            )

            path = os.path.join(
                self.output_dir,
                filename,
            )

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.output_dir,
                prefix=".cost_report_",
                suffix=".tmp",
                delete=False,
            ) as file:

                temp_path = file.name

                json.dump(
                    report,
                    file,
                    indent=4,
                    ensure_ascii=False,
                    allow_nan=False,
                )

                file.flush()
                os.fsync(file.fileno())

            os.replace(
                temp_path,
                path,
            )

            temp_path = None

            return {
                "status": "success",
                "filename": filename,
                "path": path,
                "generated_at": generated_at,
                "report": report,
            }

        except (
            OSError,
            TypeError,
            ValueError,
            OverflowError,
            RecursionError,
        ) as error:

            return {
                "status": "error",
                "message": str(error),
            }

        finally:

            if (
                temp_path
                and os.path.exists(temp_path)
            ):

                try:
                    os.remove(temp_path)

                except OSError:
                    pass

    # =====================================
    # BACKWARD COMPATIBILITY
    # =====================================

    def generate(
        self,
        cost_status,
        budget_status,
    ):

        return self.generate_report(
            cost_data=cost_status,
            budget_data=budget_status,
        )

    # =====================================
    # LIST REPORTS
    # =====================================

    def list_reports(self):

        reports = []

        try:

            with os.scandir(
                self.output_dir
            ) as entries:

                for entry in entries:

                    if not self.REPORT_PATTERN.fullmatch(
                        entry.name
                    ):
                        continue

                    try:

                        if not entry.is_file(
                            follow_symlinks=False
                        ):
                            continue

                        stat = entry.stat(
                            follow_symlinks=False
                        )

                        reports.append({
                            "filename": entry.name,
                            "path": os.path.join(
                                self.output_dir,
                                entry.name,
                            ),
                            "size_bytes": stat.st_size,
                            "modified_at": datetime.fromtimestamp(
                                stat.st_mtime,
                                tz=timezone.utc,
                            ).isoformat(),
                            "modified_timestamp": stat.st_mtime,
                        })

                    except OSError:
                        continue

            reports.sort(
                key=lambda item: item["modified_timestamp"],
                reverse=True,
            )

            for report in reports:
                report.pop(
                    "modified_timestamp",
                    None,
                )

            return {
                "status": "success",
                "total": len(reports),
                "reports": reports,
            }

        except OSError as error:

            return {
                "status": "error",
                "message": str(error),
                "total": 0,
                "reports": [],
            }

    # =====================================
    # READ REPORT
    # =====================================

    def read_report(self, filename):

        if (
            not isinstance(filename, str)
            or not self.REPORT_PATTERN.fullmatch(filename)
            or filename != os.path.basename(filename)
        ):

            return {
                "status": "error",
                "message": "Invalid report filename",
            }

        path = os.path.join(
            self.output_dir,
            filename,
        )

        try:

            if not os.path.isfile(path):

                return {
                    "status": "error",
                    "message": "Report not found",
                }

            size = os.path.getsize(path)

            if size > self.MAX_REPORT_SIZE:

                return {
                    "status": "error",
                    "message": "Report exceeds maximum allowed size",
                }

            with open(
                path,
                "r",
                encoding="utf-8",
            ) as file:

                report = json.load(file)

            if not isinstance(report, dict):

                raise ValueError(
                    "Invalid report structure"
                )

            required_fields = {
                "project",
                "report_type",
                "generated_at",
                "cost",
                "budget",
                "cloud_bursting",
            }

            if not required_fields.issubset(report):

                raise ValueError(
                    "Report is missing required fields"
                )

            for section in (
                "cost",
                "budget",
                "cloud_bursting",
            ):

                if not isinstance(report[section], dict):

                    raise ValueError(
                        f"Invalid report section: {section}"
                    )

            return {
                "status": "success",
                "report": report,
            }

        except (
            OSError,
            json.JSONDecodeError,
            ValueError,
            UnicodeDecodeError,
            RecursionError,
        ) as error:

            return {
                "status": "error",
                "message": str(error),
            }
