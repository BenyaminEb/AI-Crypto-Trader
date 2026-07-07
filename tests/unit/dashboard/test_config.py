"""Tests for DashboardConfig."""
from __future__ import annotations

from crypto_trader.dashboard.config import DashboardConfig


class TestDashboardConfigDefaults:
    """Verify default values match expected defaults."""

    def test_host_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.host == "0.0.0.0"

    def test_port_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.port == 8080

    def test_refresh_ms_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.refresh_ms == 1000

    def test_theme_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.theme == "dark"

    def test_debug_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.debug is False

    def test_cors_origins_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.cors_origins == ("*",)

    def test_max_log_lines_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.max_log_lines == 500

    def test_static_dir_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.static_dir == ""

    def test_template_dir_default(self) -> None:
        cfg = DashboardConfig()
        assert cfg.template_dir == ""


class TestDashboardConfigCustomValues:
    """Verify custom values override defaults correctly."""

    def test_all_fields_custom(self) -> None:
        cfg = DashboardConfig(
            host="127.0.0.1",
            port=9090,
            refresh_ms=500,
            theme="light",
            debug=True,
            cors_origins=("http://localhost:3000",),
            max_log_lines=200,
            static_dir="/custom/static",
            template_dir="/custom/templates",
        )
        assert cfg.host == "127.0.0.1"
        assert cfg.port == 9090
        assert cfg.refresh_ms == 500
        assert cfg.theme == "light"
        assert cfg.debug is True
        assert cfg.cors_origins == ("http://localhost:3000",)
        assert cfg.max_log_lines == 200
        assert cfg.static_dir == "/custom/static"
        assert cfg.template_dir == "/custom/templates"

    def test_partial_override(self) -> None:
        """Only override host and port, rest stay default."""
        cfg = DashboardConfig(host="0.0.0.0", port=3000)
        assert cfg.host == "0.0.0.0"
        assert cfg.port == 3000
        assert cfg.refresh_ms == 1000
        assert cfg.theme == "dark"

    def test_dataclass_type_annotation(self) -> None:
        """Verify type annotations are correct."""
        cfg = DashboardConfig()
        hints = DashboardConfig.__dataclass_fields__
        assert hints["host"].type == "str"
        assert hints["port"].type == "int"
        assert hints["refresh_ms"].type == "int"
        assert hints["theme"].type == "str"
        assert hints["debug"].type == "bool"
