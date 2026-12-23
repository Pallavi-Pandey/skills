
import copy
import os
import tempfile
import threading

import yaml

from config.validator import SettingsValidator


class SettingsManager:

    def __init__(self, config_path="config/settings.yaml"):

        self.config_path = os.path.abspath(config_path)
        self.lock = threading.RLock()
        self.settings = {}

        self.load()

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _validate_section(section):

        if (
            not isinstance(section, str)
            or not section.strip()
        ):
            raise ValueError("Section must be a non-empty string")

        return section.strip()

    # =====================================
    # LOAD
    # =====================================

    def load(self):

        with self.lock:

            if not os.path.isfile(self.config_path):
                raise FileNotFoundError(
                    f"Settings file not found: {self.config_path}"
                )

            with open(
                self.config_path,
                "r",
                encoding="utf-8",
            ) as file:

                data = yaml.safe_load(file) or {}

            if not isinstance(data, dict):
                raise ValueError(
                    "Settings file must contain a YAML object"
                )

            validation = SettingsValidator.validate(data)

            if not validation["valid"]:
                raise ValueError(
                    "Invalid settings: "
                    + "; ".join(validation["errors"])
                )

            self.settings = copy.deepcopy(data)

            return copy.deepcopy(self.settings)

    # =====================================
    # GET ALL
    # =====================================

    def get_all(self):

        with self.lock:
            return copy.deepcopy(self.settings)

    # =====================================
    # GET
    # =====================================

    def get(
        self,
        section=None,
        key=None,
        default=None,
    ):

        with self.lock:

            # Supports services.py: settings.get()
            if section is None:
                return copy.deepcopy(self.settings)

            section = self._validate_section(section)

            value = self.settings.get(section, default)

            if key is not None:

                if not isinstance(value, dict):
                    return copy.deepcopy(default)

                value = value.get(key, default)

            return copy.deepcopy(value)

    # =====================================
    # UPDATE SECTION
    # =====================================

    def update_section(self, section, values):

        section = self._validate_section(section)

        if not isinstance(values, dict):
            raise ValueError(
                "Values must be a dictionary"
            )

        with self.lock:

            if section not in self.settings:
                raise ValueError(
                    f"Unknown settings section: {section}"
                )

            if not isinstance(self.settings[section], dict):
                raise ValueError(
                    f"Settings section '{section}' must be an object"
                )

            previous = copy.deepcopy(self.settings)

            try:

                self._deep_update(
                    self.settings[section],
                    values,
                )

                validation = SettingsValidator.validate(
                    self.settings
                )

                if not validation["valid"]:
                    raise ValueError(
                        "Invalid settings: "
                        + "; ".join(validation["errors"])
                    )

                self.save()

                return copy.deepcopy(
                    self.settings[section]
                )

            except Exception:

                self.settings = previous
                raise

    # =====================================
    # DEEP UPDATE
    # =====================================

    def _deep_update(self, target, updates):

        for key, value in updates.items():

            if key not in target:
                raise ValueError(
                    f"Unknown setting: {key}"
                )

            if isinstance(target[key], dict):

                if not isinstance(value, dict):
                    raise ValueError(
                        f"Setting '{key}' must be an object"
                    )

                self._deep_update(
                    target[key],
                    value,
                )

            else:

                target[key] = copy.deepcopy(value)

    # =====================================
    # SAVE
    # =====================================

    def save(self):

        with self.lock:

            directory = os.path.dirname(self.config_path)

            if directory:
                os.makedirs(directory, exist_ok=True)

            temporary_path = None

            try:

                fd, temporary_path = tempfile.mkstemp(
                    prefix=".settings_",
                    suffix=".tmp",
                    dir=directory or ".",
                    text=True,
                )

                with os.fdopen(
                    fd,
                    "w",
                    encoding="utf-8",
                ) as file:

                    yaml.safe_dump(
                        self.settings,
                        file,
                        sort_keys=False,
                        allow_unicode=True,
                    )

                    file.flush()
                    os.fsync(file.fileno())

                os.replace(
                    temporary_path,
                    self.config_path,
                )

                return True

            except Exception:

                if temporary_path and os.path.exists(temporary_path):

                    try:
                        os.remove(temporary_path)
                    except OSError:
                        pass

                raise

    # =====================================
    # RELOAD
    # =====================================

    def reload(self):
        return self.load()
