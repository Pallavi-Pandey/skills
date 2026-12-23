
import logging
from datetime import datetime
from cloud_bursting.budget_manager import BudgetManager

__all__ = ["BudgetManager"]

logger = logging.getLogger("SmartCloud.BudgetManager")


class BudgetManager:

    def __init__(
        self,
        monthly_budget=100.0,
        warning_threshold=80.0,
        currency="USD"
    ):

        self.monthly_budget = float(monthly_budget)
        self.warning_threshold = float(warning_threshold)
        self.currency = currency

        if self.monthly_budget <= 0:
            raise ValueError("Monthly budget must be positive")

        if not 0 < self.warning_threshold <= 100:
            raise ValueError("Warning threshold must be between 0 and 100")

        self.current_spending = 0.0
        self.alerts = []
        self.created_at = datetime.now().isoformat()

    # =====================================
    # UPDATE SPENDING
    # =====================================

    def update_spending(self, amount):

        amount = float(amount)

        if amount < 0:
            raise ValueError("Spending cannot be negative")

        self.current_spending = amount

        alert = self.check_budget()

        logger.info(
            "Budget spending updated: %.4f %s",
            self.current_spending,
            self.currency
        )

        return {
            "status": "success",
            "current_spending": round(self.current_spending, 4),
            "monthly_budget": self.monthly_budget,
            "alert": alert,
            "currency": self.currency
        }

    # =====================================
    # ADD SPENDING
    # =====================================

    def add_spending(self, amount):

        amount = float(amount)

        if amount < 0:
            raise ValueError("Spending cannot be negative")

        return self.update_spending(
            self.current_spending + amount
        )

    # =====================================
    # CHECK BUDGET
    # =====================================

    def check_budget(self):

        percentage = (
            self.current_spending
            / self.monthly_budget
        ) * 100

        if percentage >= 100:
            level = "exceeded"
            message = "Monthly budget has been exceeded."

        elif percentage >= self.warning_threshold:
            level = "warning"
            message = "Monthly budget is approaching its limit."

        else:
            level = "normal"
            message = "Spending is within the budget."

        alert = {
            "level": level,
            "message": message,
            "usage_percentage": round(percentage, 2),
            "current_spending": round(self.current_spending, 4),
            "monthly_budget": self.monthly_budget,
            "remaining_budget": round(
                max(0, self.monthly_budget - self.current_spending),
                4
            ),
            "currency": self.currency,
            "timestamp": datetime.now().isoformat()
        }

        if level != "normal":
            self.alerts.append(alert)
            self.alerts = self.alerts[-500:]

            logger.warning(
                "Budget alert: %s",
                message
            )

        return alert

    # =====================================
    # GET STATUS
    # =====================================

    def get_status(self):

        percentage = (
            self.current_spending
            / self.monthly_budget
        ) * 100

        if percentage >= 100:
            status = "exceeded"
        elif percentage >= self.warning_threshold:
            status = "warning"
        else:
            status = "normal"

        return {
            "status": status,
            "monthly_budget": self.monthly_budget,
            "current_spending": round(
                self.current_spending, 4
            ),
            "remaining_budget": round(
                max(0, self.monthly_budget - self.current_spending),
                4
            ),
            "usage_percentage": round(percentage, 2),
            "warning_threshold": self.warning_threshold,
            "currency": self.currency,
            "alerts_count": len(self.alerts),
            "last_alert": (
                self.alerts[-1]
                if self.alerts
                else None
            )
        }

    # =====================================
    # GET ALERTS
    # =====================================

    def get_alerts(self, limit=50):

        limit = max(1, min(int(limit), 500))

        return {
            "status": "success",
            "total": len(self.alerts),
            "alerts": self.alerts[-limit:]
        }

    # =====================================
    # UPDATE BUDGET
    # =====================================

    def set_budget(self, amount):

        amount = float(amount)

        if amount <= 0:
            raise ValueError("Budget must be positive")

        self.monthly_budget = amount

        alert = self.check_budget()

        return {
            "status": "success",
            "monthly_budget": self.monthly_budget,
            "alert": alert,
            "currency": self.currency
        }

    # =====================================
    # RESET MONTHLY SPENDING
    # =====================================

    def reset_monthly_spending(self):

        self.current_spending = 0.0
        self.alerts.clear()

        logger.info("Monthly spending has been reset.")

        return {
            "status": "success",
            "message": "Monthly spending reset successfully",
            "current_spending": 0.0,
            "currency": self.currency
        }
