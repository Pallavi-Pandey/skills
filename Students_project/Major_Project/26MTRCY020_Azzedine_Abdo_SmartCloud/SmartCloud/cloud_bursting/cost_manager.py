
import math
import time

from datetime import datetime


class CostManager:

    def __init__(
        self,
        private_instance_cost=0.02,
        public_instance_cost=0.05,
        currency="USD",
    ):

        self.private_instance_cost = self._validate_rate(
            private_instance_cost,
            "Private instance cost",
        )

        self.public_instance_cost = self._validate_rate(
            public_instance_cost,
            "Public instance cost",
        )

        if not isinstance(currency, str) or not currency.strip():
            raise ValueError("Valid currency is required")

        self.currency = currency.strip()

        self.instances = {}
        self.transactions = []
        self.total_cost = 0.0

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_rate(value, name="Hourly rate"):

        if isinstance(value, bool):
            raise ValueError(
                f"{name} must be a valid number"
            )

        try:
            value = float(value)

        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                f"{name} must be a valid number"
            )

        if not math.isfinite(value) or value < 0:
            raise ValueError(
                f"{name} must be finite and non-negative"
            )

        return value

    @staticmethod
    def _validate_timestamp(value):

        if isinstance(value, bool):
            raise ValueError(
                "Invalid instance start timestamp"
            )

        if isinstance(value, datetime):
            value = value.timestamp()

        elif isinstance(value, str):

            try:
                value = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                ).timestamp()

            except (ValueError, TypeError, OverflowError):
                raise ValueError(
                    "Invalid instance start timestamp"
                )

        try:
            value = float(value)

        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "Invalid instance start timestamp"
            )

        if not math.isfinite(value):
            raise ValueError(
                "Instance start timestamp must be finite"
            )

        if value > time.time():
            raise ValueError(
                "Instance start timestamp cannot be in the future"
            )

        if value < 0:
            raise ValueError(
                "Instance start timestamp cannot be negative"
            )

        return value

    # =====================================
    # TRANSACTION HISTORY
    # =====================================

    def _record_transaction(self, transaction):

        self.transactions.append(
            transaction.copy()
        )

        # Keep memory usage bounded.
        if len(self.transactions) > 10000:
            self.transactions = self.transactions[-10000:]

    # =====================================
    # REGISTER INSTANCE
    # =====================================

    def register_instance(
        self,
        instance_id,
        pool="private",
        started_at=None,
    ):

        if (
            not isinstance(instance_id, str)
            or not instance_id.strip()
        ):
            raise ValueError(
                "Valid instance ID is required"
            )

        instance_id = instance_id.strip()

        if pool not in ("private", "public"):
            raise ValueError(
                "Pool must be private or public"
            )

        if instance_id in self.instances:
            return False

        rate = (
            self.public_instance_cost
            if pool == "public"
            else self.private_instance_cost
        )

        start_time = (
            time.time()
            if started_at is None
            else self._validate_timestamp(started_at)
        )

        self.instances[instance_id] = {
            "id": instance_id,
            "pool": pool,
            "hourly_rate": rate,
            "started_at": start_time,
            "created_at": datetime.fromtimestamp(
                start_time
            ).isoformat(),
            "accumulated_cost": 0.0,
        }

        self._record_transaction({
            "event": "instance_started",
            "instance_id": instance_id,
            "pool": pool,
            "hourly_rate": rate,
            "currency": self.currency,
            "timestamp": datetime.now().isoformat(),
        })

        return True

    # =====================================
    # RESTORE INSTANCE
    # =====================================

    def restore_instance(
        self,
        instance_id,
        pool="private",
        started_at=None,
        accumulated_cost=0.0,
        hourly_rate=None,
    ):

        if (
            not isinstance(instance_id, str)
            or not instance_id.strip()
        ):
            raise ValueError(
                "Valid instance ID is required"
            )

        instance_id = instance_id.strip()

        if pool not in ("private", "public"):
            raise ValueError(
                "Pool must be private or public"
            )

        if instance_id in self.instances:
            return False

        if hourly_rate is None:

            hourly_rate = (
                self.public_instance_cost
                if pool == "public"
                else self.private_instance_cost
            )

        hourly_rate = self._validate_rate(
            hourly_rate
        )

        accumulated_cost = self._validate_rate(
            accumulated_cost,
            "Accumulated cost",
        )

        start_time = (
            time.time()
            if started_at is None
            else self._validate_timestamp(started_at)
        )

        self.instances[instance_id] = {
            "id": instance_id,
            "pool": pool,
            "hourly_rate": hourly_rate,
            "started_at": start_time,
            "created_at": datetime.fromtimestamp(
                start_time
            ).isoformat(),
            "accumulated_cost": accumulated_cost,
        }

        self._record_transaction({
            "event": "instance_restored",
            "instance_id": instance_id,
            "pool": pool,
            "hourly_rate": hourly_rate,
            "accumulated_cost": accumulated_cost,
            "currency": self.currency,
            "timestamp": datetime.now().isoformat(),
        })

        return True

    # =====================================
    # CALCULATE INSTANCE COST
    # =====================================

    def calculate_instance_cost(self, instance_id):

        instance = self.instances.get(instance_id)

        if not instance:
            return 0.0

        return self.calculate_cost_from_record(
            instance
        )

    # =====================================
    # COST FROM RECORD
    # =====================================

    def calculate_cost_from_record(self, instance):

        if not isinstance(instance, dict):
            return 0.0

        try:

            started_at = self._validate_timestamp(
                instance["started_at"]
            )

            hourly_rate = self._validate_rate(
                instance["hourly_rate"]
            )

            accumulated_cost = self._validate_rate(
                instance.get("accumulated_cost", 0.0),
                "Accumulated cost",
            )

            elapsed_hours = max(
                0.0,
                (time.time() - started_at) / 3600,
            )

            return round(
                accumulated_cost
                + elapsed_hours * hourly_rate,
                6,
            )

        except (KeyError, TypeError, ValueError):

            return 0.0

    # =====================================
    # REMOVE INSTANCE
    # =====================================

    def remove_instance(self, instance_id):

        instance = self.instances.get(instance_id)

        if not instance:
            return None

        cost = self.calculate_cost_from_record(
            instance
        )

        self.instances.pop(
            instance_id,
            None,
        )

        self.total_cost = round(
            self.total_cost + cost,
            6,
        )

        transaction = {
            "event": "instance_stopped",
            "instance_id": instance_id,
            "pool": instance["pool"],
            "hourly_rate": instance["hourly_rate"],
            "cost": cost,
            "currency": self.currency,
            "started_at": instance["created_at"],
            "removed_at": datetime.now().isoformat(),
        }

        self._record_transaction(transaction)

        return transaction.copy()

    # =====================================
    # UPDATE INSTANCE RATE
    # =====================================

    def update_instance_rate(
        self,
        instance_id,
        hourly_rate,
    ):

        instance = self.instances.get(
            instance_id
        )

        if not instance:
            return False

        hourly_rate = self._validate_rate(
            hourly_rate
        )

        current_cost = self.calculate_instance_cost(
            instance_id
        )

        instance["accumulated_cost"] = current_cost
        instance["started_at"] = time.time()
        instance["hourly_rate"] = hourly_rate

        self._record_transaction({
            "event": "instance_rate_updated",
            "instance_id": instance_id,
            "hourly_rate": hourly_rate,
            "accumulated_cost": current_cost,
            "currency": self.currency,
            "timestamp": datetime.now().isoformat(),
        })

        return True

    # =====================================
    # CURRENT COST
    # =====================================

    def get_current_cost(self):

        running_cost = sum(
            self.calculate_instance_cost(instance_id)
            for instance_id in self.instances
        )

        return round(
            self.total_cost + running_cost,
            6,
        )

    # =====================================
    # COST BREAKDOWN
    # =====================================

    def get_cost_breakdown(self):

        private_cost = 0.0
        public_cost = 0.0

        for instance_id, instance in self.instances.items():

            cost = self.calculate_instance_cost(
                instance_id
            )

            if instance["pool"] == "public":
                public_cost += cost
            else:
                private_cost += cost

        for transaction in self.transactions:

            if transaction.get("event") != "instance_stopped":
                continue

            cost = float(
                transaction.get("cost", 0)
            )

            if transaction.get("pool") == "public":
                public_cost += cost
            else:
                private_cost += cost

        return {
            "private_cost": round(private_cost, 6),
            "public_cost": round(public_cost, 6),
            "total_cost": round(
                private_cost + public_cost,
                6,
            ),
            "currency": self.currency,
        }

    # =====================================
    # COST HISTORY
    # =====================================

    def get_history(self, limit=100):

        try:
            limit = int(limit)

        except (TypeError, ValueError, OverflowError):
            limit = 100

        limit = max(
            1,
            min(limit, 10000),
        )

        return [
            transaction.copy()
            for transaction in self.transactions[-limit:]
        ]

    # =====================================
    # INSTANCE DETAILS
    # =====================================

    def get_instances(self):

        result = []

        for instance_id, instance in self.instances.items():

            result.append({
                **instance,
                "current_cost": self.calculate_instance_cost(
                    instance_id
                ),
            })

        return result

    # =====================================
    # STATUS
    # =====================================

    def get_status(self):

        breakdown = self.get_cost_breakdown()

        running_cost = sum(
            self.calculate_instance_cost(instance_id)
            for instance_id in self.instances
        )

        return {
            "status": "success",
            "currency": self.currency,
            "total_cost": self.get_current_cost(),
            "completed_cost": round(
                self.total_cost,
                6,
            ),
            "running_cost": round(
                running_cost,
                6,
            ),
            "active_instances": len(self.instances),
            "private_instances": sum(
                1 for instance in self.instances.values()
                if instance["pool"] == "private"
            ),
            "public_instances": sum(
                1 for instance in self.instances.values()
                if instance["pool"] == "public"
            ),
            "breakdown": breakdown,
            "instances": self.get_instances(),
            "transactions": self.get_history(50),
        }

    # =====================================
    # RESET
    # =====================================

    def reset(self):

        self.instances.clear()
        self.transactions.clear()
        self.total_cost = 0.0

        return True
