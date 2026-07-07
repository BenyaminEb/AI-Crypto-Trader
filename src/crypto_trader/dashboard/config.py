"""Dashboard configuration."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DashboardConfig:
    """Configuration for the live monitoring dashboard."""

    host: str = "0.0.0.0"
    port: int = 8080
    refresh_ms: int = 1000
    theme: str = "dark"  # dark | light
    debug: bool = False
    cors_origins: tuple[str, ...] = ("*",)
    max_log_lines: int = 500
    static_dir: str = ""
    template_dir: str = ""
    data_dir: str = "runtime_output"
