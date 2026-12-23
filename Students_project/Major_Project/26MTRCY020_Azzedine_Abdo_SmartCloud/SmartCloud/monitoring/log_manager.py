
import logging
import os
import re
import threading

from pathlib import Path
from logging.handlers import RotatingFileHandler


class LogManager:

    def __init__(
        self,
        log_dir="data/logs",
        log_level="INFO",
        max_bytes=5 * 1024 * 1024,
        backup_count=5,
    ):

        self.log_dir = Path(log_dir).expanduser().resolve()

        self.log_level = self._validate_log_level(
            log_level
        )

        self.max_bytes = self._validate_integer(
            max_bytes,
            "max_bytes",
            minimum=1024,
        )

        self.backup_count = self._validate_integer(
            backup_count,
            "backup_count",
            minimum=0,
        )

        self.loggers = {}
        self.root_logger = None

        self.handlers = []

        self.lock = threading.RLock()
        self.closed = False

        self.log_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_integer(value, name, minimum):

        if isinstance(value, bool):
            raise ValueError(
                f"{name} must be an integer"
            )

        try:
            value = int(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                f"{name} must be an integer"
            )

        if value < minimum:
            raise ValueError(
                f"{name} must be at least {minimum}"
            )

        return value

    @staticmethod
    def _validate_log_level(level):

        if isinstance(level, bool):
            raise ValueError(
                "Invalid logging level"
            )

        if isinstance(level, int):
            if level not in (
                logging.DEBUG,
                logging.INFO,
                logging.WARNING,
                logging.ERROR,
                logging.CRITICAL,
            ):
                raise ValueError(
                    "Invalid logging level"
                )

            return level

        if not isinstance(level, str):
            raise ValueError(
                "Logging level must be a string or integer"
            )

        normalized = level.strip().upper()

        allowed = {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }

        if normalized not in allowed:
            raise ValueError(
                f"Invalid logging level: {level}"
            )

        return getattr(
            logging,
            normalized,
        )

    # =====================================
    # FILE PATH VALIDATION
    # =====================================

    def _get_log_path(self, filename):

        if not isinstance(filename, str):
            raise ValueError(
                "Log filename must be a string"
            )

        filename = filename.strip()

        if not filename:
            raise ValueError(
                "Log filename cannot be empty"
            )

        if (
            filename in (".", "..")
            or "/" in filename
            or "\\" in filename
            or "\x00" in filename
        ):
            raise ValueError(
                "Invalid log filename"
            )

        if not filename.lower().endswith(".log"):
            filename += ".log"

        path = (
            self.log_dir / filename
        ).resolve()

        if path.parent != self.log_dir:
            raise ValueError(
                "Log file must remain inside log directory"
            )

        return path

    # =====================================
    # FORMATTER
    # =====================================

    @staticmethod
    def _create_formatter():

        return logging.Formatter(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )

    # =====================================
    # CREATE HANDLERS
    # =====================================

    def _create_handlers(self, filename):

        formatter = self._create_formatter()

        console_handler = logging.StreamHandler()

        console_handler.setLevel(
            self.log_level
        )

        console_handler.setFormatter(
            formatter
        )

        file_handler = RotatingFileHandler(
            self._get_log_path(filename),
            maxBytes=self.max_bytes,
            backupCount=self.backup_count,
            encoding="utf-8",
            delay=True,
        )

        file_handler.setLevel(
            self.log_level
        )

        file_handler.setFormatter(
            formatter
        )

        return [
            console_handler,
            file_handler,
        ]

    # =====================================
    # GET LOGGER
    # =====================================

    def get_logger(
        self,
        name,
        filename=None,
    ):

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                "Logger name must be a non-empty string"
            )

        name = name.strip()

        with self.lock:

            if self.closed:
                raise RuntimeError(
                    "LogManager is closed"
                )

            if name in self.loggers:
                return self.loggers[name]

            logger = logging.getLogger(name)

            logger.setLevel(
                self.log_level
            )

            logger.propagate = False

            # Do not silently adopt handlers owned by
            # another logging configuration.
            if logger.handlers:

                raise RuntimeError(
                    f"Logger '{name}' already has handlers "
                    "managed outside this LogManager"
                )

            log_filename = filename or (
                re.sub(
                    r"[^a-zA-Z0-9_.-]",
                    "_",
                    name,
                ) + ".log"
            )

            handlers = self._create_handlers(
                log_filename
            )

            try:

                for handler in handlers:
                    logger.addHandler(handler)
                    self.handlers.append(
                        (logger, handler)
                    )

            except Exception:

                for handler in handlers:

                    logger.removeHandler(handler)
                    handler.close()

                raise

            self.loggers[name] = logger

            return logger

    # =====================================
    # CONFIGURE ROOT LOGGER
    # =====================================

    def configure_root_logger(self):

        with self.lock:

            if self.closed:
                raise RuntimeError(
                    "LogManager is closed"
                )

            root = logging.getLogger()

            root.setLevel(
                self.log_level
            )

            if self.root_logger is not None:
                return root

            # Avoid replacing handlers installed by
            # another application component.
            if root.handlers:
                return root

            handlers = self._create_handlers(
                "smartcloud.log"
            )

            try:

                for handler in handlers:

                    root.addHandler(handler)

                    self.handlers.append(
                        (root, handler)
                    )

            except Exception:

                for handler in handlers:

                    root.removeHandler(handler)
                    handler.close()

                raise

            self.root_logger = root

            return root

    # =====================================
    # CHANGE LOG LEVEL
    # =====================================

    def set_log_level(self, level):

        new_level = self._validate_log_level(
            level
        )

        with self.lock:

            if self.closed:
                raise RuntimeError(
                    "LogManager is closed"
                )

            self.log_level = new_level

            for logger in self.loggers.values():

                logger.setLevel(
                    new_level
                )

                for handler in logger.handlers:
                    handler.setLevel(
                        new_level
                    )

            if self.root_logger is not None:

                self.root_logger.setLevel(
                    new_level
                )

                for handler in self.root_logger.handlers:
                    handler.setLevel(
                        new_level
                    )

            return {
                "status": "success",
                "log_level": logging.getLevelName(
                    new_level
                ),
            }

    # =====================================
    # GET STATUS
    # =====================================

    def get_status(self):

        with self.lock:

            return {
                "log_directory": str(
                    self.log_dir
                ),

                "log_level": logging.getLevelName(
                    self.log_level
                ),

                "registered_loggers": len(
                    self.loggers
                ),

                "active_handlers": sum(
                    1
                    for _, handler in self.handlers
                    if not handler._closed
                ),

                "root_configured": (
                    self.root_logger is not None
                ),

                "closed": self.closed,
            }

    # =====================================
    # CLOSE
    # =====================================

    def close(self):

        with self.lock:

            if self.closed:
                return {
                    "status": "success",
                    "message": "LogManager already closed",
                }

            errors = []

            for logger, handler in self.handlers[:]:

                try:

                    handler.flush()

                except Exception as exc:

                    errors.append(
                        str(exc)
                    )

                try:

                    logger.removeHandler(
                        handler
                    )

                except Exception as exc:

                    errors.append(
                        str(exc)
                    )

                try:

                    handler.close()

                except Exception as exc:

                    errors.append(
                        str(exc)
                    )

            self.handlers.clear()
            self.loggers.clear()

            self.root_logger = None
            self.closed = True

            if errors:

                return {
                    "status": "warning",
                    "message": "LogManager closed with errors",
                    "errors": errors,
                }

            return {
                "status": "success",
                "message": "LogManager closed successfully",
            }

    # =====================================
    # CONTEXT MANAGER
    # =====================================

    def __enter__(self):

        if self.closed:
            raise RuntimeError(
                "LogManager is closed"
            )

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):

        self.close()

        return False
