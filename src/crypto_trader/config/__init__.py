"""Application configuration.

Environment variable loading and typed settings
using pydantic-settings.
"""

from crypto_trader.config.settings import get_settings, AppSettings

__all__ = [
    "get_settings",
    "AppSettings",
]
