
import asyncio
import copy
import logging
import math
import uuid

from collections import deque
from datetime import datetime, timezone


logger = logging.getLogger("SmartCloud.NotificationManager")


class NotificationManager:

    ALLOWED_SEVERITIES = {
        "info",
        "warning",
        "critical",
        "success",
    }

    def __init__(self, history_limit=500):

        if isinstance(history_limit, bool):
            raise ValueError(
                "history_limit must be a positive integer"
            )

        try:
            history_limit = int(history_limit)
        except (TypeError, ValueError):
            raise ValueError(
                "history_limit must be a positive integer"
            )

        if history_limit < 1:
            raise ValueError(
                "history_limit must be at least 1"
            )

        self.history_limit = history_limit

        self.notifications = deque(
            maxlen=self.history_limit
        )

        self.lock = asyncio.Lock()

        self.total_sent = 0
        self.total_deleted = 0
        self.total_read = 0

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_text(value, name, max_length=1000):

        if value is None:
            raise ValueError(
                f"{name} is required"
            )

        value = str(value).strip()

        if not value:
            raise ValueError(
                f"{name} cannot be empty"
            )

        if len(value) > max_length:
            raise ValueError(
                f"{name} exceeds {max_length} characters"
            )

        return value

    @classmethod
    def _validate_severity(cls, severity):

        if not isinstance(severity, str):
            raise ValueError(
                "Invalid notification severity"
            )

        severity = severity.lower().strip()

        if severity not in cls.ALLOWED_SEVERITIES:
            raise ValueError(
                "Invalid notification severity"
            )

        return severity

    @staticmethod
    def _validate_limit(limit, maximum):

        if isinstance(limit, bool):
            raise ValueError(
                "limit must be a positive integer"
            )

        try:
            limit = int(limit)
        except (TypeError, ValueError):
            raise ValueError(
                "limit must be a positive integer"
            )

        if limit < 1:
            raise ValueError(
                "limit must be at least 1"
            )

        return min(limit, maximum)

    # =====================================
    # SEND NOTIFICATION
    # =====================================

    async def send_notification(
        self,
        title,
        message,
        severity="info",
        category="system",
        metadata=None,
    ):

        title = self._validate_text(
            title,
            "title",
            max_length=200,
        )

        message = self._validate_text(
            message,
            "message",
            max_length=5000,
        )

        category = self._validate_text(
            category,
            "category",
            max_length=100,
        )

        severity = self._validate_severity(
            severity
        )

        if metadata is None:
            metadata = {}

        if not isinstance(metadata, dict):
            raise ValueError(
                "metadata must be a dictionary"
            )

        # Copy before storing to prevent external mutation.
        safe_metadata = copy.deepcopy(metadata)

        notification = {
            "id": f"notification-{uuid.uuid4().hex}",

            "title": title,
            "message": message,

            "severity": severity,
            "category": category,

            "metadata": safe_metadata,

            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "read": False,
        }

        async with self.lock:

            self.notifications.append(
                notification
            )

            self.total_sent += 1

        if severity in ("warning", "critical"):

            logger.warning(
                "%s: %s",
                title,
                message,
            )

        else:

            logger.info(
                "%s: %s",
                title,
                message,
            )

        return copy.deepcopy(notification)

    # =====================================
    # GET NOTIFICATIONS
    # =====================================

    async def get_notifications(
        self,
        limit=50,
        unread_only=False,
    ):

        if not isinstance(unread_only, bool):
            raise ValueError(
                "unread_only must be a boolean"
            )

        limit = self._validate_limit(
            limit,
            self.history_limit,
        )

        async with self.lock:

            records = list(
                self.notifications
            )

            unread_count = sum(
                1
                for item in records
                if not item["read"]
            )

            if unread_only:

                records = [
                    item
                    for item in records
                    if not item["read"]
                ]

            records = records[-limit:]

            records.reverse()

            return {
                "total": len(records),

                "unread": unread_count,

                "notifications": copy.deepcopy(
                    records
                ),
            }

    # =====================================
    # GET SINGLE NOTIFICATION
    # =====================================

    async def get_notification(self, notification_id):

        async with self.lock:

            for notification in self.notifications:

                if notification["id"] == notification_id:

                    return copy.deepcopy(
                        notification
                    )

        return None

    # =====================================
    # MARK AS READ
    # =====================================

    async def mark_as_read(self, notification_id):

        async with self.lock:

            for notification in self.notifications:

                if notification["id"] == notification_id:

                    if not notification["read"]:

                        notification["read"] = True
                        self.total_read += 1

                    return {
                        "status": "success",
                        "message": "Notification marked as read",
                        "notification_id": notification_id,
                    }

        return {
            "status": "error",
            "message": "Notification not found",
            "notification_id": notification_id,
        }

    # =====================================
    # MARK ALL AS READ
    # =====================================

    async def mark_all_as_read(self):

        updated = 0

        async with self.lock:

            for notification in self.notifications:

                if not notification["read"]:

                    notification["read"] = True
                    updated += 1

            self.total_read += updated

        return {
            "status": "success",
            "message": "All notifications marked as read",
            "updated": updated,
        }

    # =====================================
    # DELETE NOTIFICATION
    # =====================================

    async def delete_notification(self, notification_id):

        async with self.lock:

            original_count = len(
                self.notifications
            )

            remaining = [
                item
                for item in self.notifications
                if item["id"] != notification_id
            ]

            if len(remaining) == original_count:

                return {
                    "status": "error",
                    "message": "Notification not found",
                    "notification_id": notification_id,
                }

            self.notifications = deque(
                remaining,
                maxlen=self.history_limit,
            )

            self.total_deleted += 1

            return {
                "status": "success",
                "message": "Notification deleted",
                "notification_id": notification_id,
            }

    # =====================================
    # CLEAR NOTIFICATIONS
    # =====================================

    async def clear_notifications(self):

        async with self.lock:

            deleted = len(
                self.notifications
            )

            self.notifications.clear()

        return {
            "status": "success",
            "message": "Notifications cleared",
            "deleted": deleted,
        }

    # =====================================
    # GET STATUS
    # =====================================

    async def get_status(self):

        async with self.lock:

            unread = sum(
                1
                for item in self.notifications
                if not item["read"]
            )

            return {
                "total_sent": self.total_sent,

                "stored_notifications": len(
                    self.notifications
                ),

                "unread_notifications": unread,

                "read_notifications": (
                    len(self.notifications) - unread
                ),

                "total_read": self.total_read,

                "total_deleted": self.total_deleted,

                "history_limit": self.history_limit,
            }
