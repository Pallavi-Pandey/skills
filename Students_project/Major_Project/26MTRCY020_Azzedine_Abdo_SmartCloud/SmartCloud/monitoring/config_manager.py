
from config.settings_manager import SettingsManager


class ConfigManager(SettingsManager):
    """Compatibility alias for the central settings manager."""

    pass


__all__ = [
    "ConfigManager",
    "SettingsManager",
]
