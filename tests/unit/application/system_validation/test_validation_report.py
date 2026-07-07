"""Tests for validation_report module — ValidationReport, ReportExporter."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from crypto_trader.application.system_validation.validation_report import (
    ReportExporter,
    ValidationReport,
)


class TestValidationReport:
    """Test ValidationReport dataclass and serialization methods."""

    def test_default_values(self):
        r = ValidationReport()
        assert r.timestamp is not None
        assert r.subsystem_results == []
        assert r.subsystem_pass_rate == 0.0
        assert r.pipeline_a_result == {}
        assert r.pipeline_b_result == {}
        assert r.integration_report == {}
        assert r.stress_reports == []
        assert r.failure_reports == []
        assert r.benchmarks == []
        assert r.total_subsystems == 0
        assert r.passed_subsystems == 0
        assert r.failed_subsystems == 0
        assert r.overall_status == "PASS"
        assert r.system_info == {}

    def test_custom_values(self):
        r = ValidationReport(
            overall_status="FAIL",
            total_subsystems=10,
            passed_subsystems=7,
            failed_subsystems=3,
            subsystem_pass_rate=70.0,
        )
        assert r.overall_status == "FAIL"
        assert r.total_subsystems == 10
        assert r.subsystem_pass_rate == 70.0

    def test_to_dict_structure(self):
        r = ValidationReport(
            subsystem_results=[{"subsystem": "MD", "status": "PASS", "tests_passed": 2, "tests_failed": 0}],
            subsystem_pass_rate=100.0,
            pipeline_a_result={"success": True, "stages_passed": 6, "stages_total": 6},
            pipeline_b_result={"success": True, "stages_passed": 4, "stages_total": 4},
            integration_report={"total_tests": 5, "passed": 5, "failed": 0, "success_rate": 100.0},
            total_subsystems=1,
            passed_subsystems=1,
            system_info={"python": "3.12", "os": "linux"},
        )
        d = r.to_dict()
        assert d["overall_status"] == "PASS"
        assert d["subsystem_pass_rate"] == 100.0
        assert d["total_subsystems"] == 1
        assert d["passed_subsystems"] == 1
        assert d["pipeline_a"]["success"] is True
        assert d["pipeline_b"]["success"] is True
        assert d["integration"]["success_rate"] == 100.0
        assert d["system_info"]["python"] == "3.12"
        assert "timestamp" in d

    def test_to_dict_empty_report(self):
        r = ValidationReport()
        d = r.to_dict()
        assert d["subsystem_results"] == []
        assert d["pipeline_a"] == {}
        assert d["stress_tests"] == []
        assert d["failure_tests"] == []
        assert d["benchmarks"] == []

    def test_to_json_valid_json(self):
        r = ValidationReport()
        json_str = r.to_json()
        parsed = json.loads(json_str)
        assert parsed["overall_status"] == "PASS"
        assert parsed["subsystem_pass_rate"] == 0.0

    def test_to_json_with_indent(self):
        r = ValidationReport()
        json_str = r.to_json(indent=4)
        assert "    " in json_str  # 4-space indent

    def test_to_json_handles_datetime(self):
        r = ValidationReport()
        json_str = r.to_json()
        parsed = json.loads(json_str)
        assert "timestamp" in parsed
        assert "T" in parsed["timestamp"]

    def test_to_markdown_header(self):
        r = ValidationReport()
        md = r.to_markdown()
        assert "# System Validation Report" in md
        assert "**Timestamp:**" in md
        assert "**Status:**" in md
        assert "**Subsystem Pass Rate:**" in md

    @pytest.mark.parametrize("status", ["PASS", "FAIL", "WARN"])
    def test_to_markdown_status(self, status):
        r = ValidationReport(overall_status=status)
        md = r.to_markdown()
        assert f"**Status:** {status}" in md

    def test_to_markdown_with_subsystem_results(self):
        r = ValidationReport(
            subsystem_results=[
                {"subsystem": "MarketData", "status": "PASS", "tests_passed": 2, "tests_failed": 0},
                {"subsystem": "Indicators", "status": "FAIL", "tests_passed": 1, "tests_failed": 2},
            ],
        )
        md = r.to_markdown()
        assert "MarketData" in md
        assert "Indicators" in md
        assert "Subsystem Validation" in md
        assert "| Subsystem | Status | Tests Passed | Tests Failed |" in md

    def test_to_markdown_with_pipeline_results(self):
        r = ValidationReport(
            pipeline_a_result={"success": True, "stages_passed": 6, "stages_total": 6},
            pipeline_b_result={"success": False, "stages_passed": 2, "stages_total": 4, "errors": ["Backtest failed"]},
        )
        md = r.to_markdown()
        assert "Pipeline A" in md
        assert "Pipeline B" in md
        assert "PASS" in md
        assert "FAIL" in md
        assert "Backtest failed" in md

    def test_to_markdown_with_integration(self):
        r = ValidationReport(
            integration_report={"total_tests": 10, "passed": 8, "failed": 2, "success_rate": 80.0},
        )
        md = r.to_markdown()
        assert "Integration Tests" in md
        assert "80.0%" in md
        assert "10" in md
        assert "8" in md
        assert "2" in md

    def test_to_markdown_with_stress_reports(self):
        r = ValidationReport(
            stress_reports=[
                {"symbols": 10, "duration_sec": 1.5, "ops_per_sec": 100.0,
                 "avg_latency_ms": 5.0, "p95_latency_ms": 10.0, "errors": 0},
            ],
        )
        md = r.to_markdown()
        assert "Stress Tests" in md
        assert "1.50" in md
        assert "100.0" in md

    def test_to_markdown_with_failure_reports(self):
        r = ValidationReport(
            failure_reports=[
                {"scenario": "redis_unavailable", "recovered": True, "data_loss": False, "error_message": ""},
                {"scenario": "exchange_timeout", "recovered": False, "data_loss": True, "error_message": "timeout"},
            ],
        )
        md = r.to_markdown()
        assert "Failure Recovery Tests" in md
        assert "redis_unavailable" in md
        assert "exchange_timeout" in md
        assert "True" in md
        assert "False" in md

    def test_to_markdown_with_benchmarks(self):
        r = ValidationReport(
            benchmarks=[
                {"component": "IndicatorEngine", "operation": "sma", "trials": 100,
                 "avg_time_ms": 0.5, "min_time_ms": 0.1, "max_time_ms": 1.0},
            ],
        )
        md = r.to_markdown()
        assert "Benchmarks" in md
        assert "IndicatorEngine" in md
        assert "0.5000" in md  # avg rounded to 4

    def test_to_markdown_no_data_sections(self):
        """Sections with no data still appear but are empty."""
        r = ValidationReport()
        md = r.to_markdown()
        assert "Subsystem Validation" in md
        assert "Pipeline Validation" in md
        assert "Integration Tests" in md
        assert "Stress Tests" in md
        assert "Failure Recovery Tests" in md
        assert "Benchmarks" in md

    def test_to_markdown_pass_rate_format(self):
        r = ValidationReport(subsystem_pass_rate=85.5)
        md = r.to_markdown()
        assert "85.5%" in md

    def test_pipeline_without_errors(self):
        r = ValidationReport(
            pipeline_a_result={"success": True, "stages_passed": 6, "stages_total": 6},
        )
        md = r.to_markdown()
        # No "Errors:" line should appear when errors key is absent/null
        assert "**Errors:**" not in md

    def test_failure_report_truncated_error(self):
        """Error message truncated to 50 chars."""
        r = ValidationReport(
            failure_reports=[
                {"scenario": "crash", "recovered": False, "data_loss": True,
                 "error_message": "x" * 100},
            ],
        )
        md = r.to_markdown()
        assert len("x" * 50) in [len("x" * 50)]
        # The truncation happens via [:50] in the template
        assert "x" * 50 in md
        assert "x" * 60 not in md

    def test_to_json_with_all_data(self):
        r = ValidationReport(
            overall_status="FAIL",
            subsystem_pass_rate=50.0,
            subsystem_results=[{"subsystem": "X", "status": "FAIL", "tests_passed": 0, "tests_failed": 2}],
            pipeline_a_result={"success": False, "stages_passed": 3, "stages_total": 6, "errors": ["md error"]},
            benchmarks=[{"component": "C", "operation": "O", "trials": 1, "avg_time_ms": 0.1, "min_time_ms": 0.1, "max_time_ms": 0.1}],
        )
        d = r.to_dict()
        assert d["overall_status"] == "FAIL"
        assert len(d["subsystem_results"]) == 1
        assert len(d["benchmarks"]) == 1
        assert d["pipeline_a"]["success"] is False


class TestReportExporter:
    """Test ReportExporter writes files correctly."""

    def test_to_json_writes_file(self):
        r = ValidationReport()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
            path = f.name

        try:
            ReportExporter.to_json(r, path)
            assert os.path.exists(path)
            with open(path) as f:
                content = f.read()
            parsed = json.loads(content)
            assert parsed["overall_status"] == "PASS"
        finally:
            os.unlink(path)

    def test_to_markdown_writes_file(self):
        r = ValidationReport()
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w") as f:
            path = f.name

        try:
            ReportExporter.to_markdown(r, path)
            assert os.path.exists(path)
            with open(path) as f:
                content = f.read()
            assert "# System Validation Report" in content
        finally:
            os.unlink(path)

    def test_to_csv_writes_file(self):
        r = ValidationReport(
            benchmarks=[
                {"component": "IE", "operation": "sma", "trials": 10,
                 "avg_time_ms": 0.5, "min_time_ms": 0.1, "max_time_ms": 1.0},
                {"component": "SE", "operation": "eval", "trials": 20,
                 "avg_time_ms": 2.0, "min_time_ms": 1.0, "max_time_ms": 5.0},
            ],
        )
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w") as f:
            path = f.name

        try:
            ReportExporter.to_csv(r, path)
            assert os.path.exists(path)
            with open(path) as f:
                lines = f.readlines()
            assert len(lines) == 3  # header + 2 data rows
            assert lines[0].strip() == "Component,Operation,Trials,Avg_ms,Min_ms,Max_ms"
            assert "IE,sma,10,0.5,0.1,1.0" in lines[1]
        finally:
            os.unlink(path)

    def test_to_csv_empty_benchmarks(self):
        r = ValidationReport()
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w") as f:
            path = f.name

        try:
            ReportExporter.to_csv(r, path)
            assert os.path.exists(path)
            with open(path) as f:
                lines = f.readlines()
            assert len(lines) == 1  # header only
        finally:
            os.unlink(path)

    def test_to_json_overwrites_existing(self):
        r1 = ValidationReport(overall_status="PASS")
        r2 = ValidationReport(overall_status="FAIL")
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
            path = f.name

        try:
            ReportExporter.to_json(r1, path)
            ReportExporter.to_json(r2, path)
            with open(path) as f:
                content = f.read()
            assert '"FAIL"' in content
        finally:
            os.unlink(path)

    def test_exporter_static_methods_available(self):
        assert callable(ReportExporter.to_json)
        assert callable(ReportExporter.to_markdown)
        assert callable(ReportExporter.to_csv)
