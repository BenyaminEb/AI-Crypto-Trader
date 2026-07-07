"""ValidationReport — comprehensive validation reporting.

Aggregates all validation, integration, stress, failure, and benchmark
results into a single report. Exports to JSON, CSV, Markdown.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass
class ValidationReport:
    """Complete system validation report.

    Aggregates results from all validation phases.
    """
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Subsystem validation
    subsystem_results: list[dict[str, Any]] = field(default_factory=list)
    subsystem_pass_rate: float = 0.0

    # Pipeline validation
    pipeline_a_result: dict[str, Any] = field(default_factory=dict)
    pipeline_b_result: dict[str, Any] = field(default_factory=dict)

    # Integration tests
    integration_report: dict[str, Any] = field(default_factory=dict)

    # Stress tests
    stress_reports: list[dict[str, Any]] = field(default_factory=list)

    # Failure tests
    failure_reports: list[dict[str, Any]] = field(default_factory=list)

    # Benchmarks
    benchmarks: list[dict[str, Any]] = field(default_factory=list)

    # Summary
    total_subsystems: int = 0
    passed_subsystems: int = 0
    failed_subsystems: int = 0
    overall_status: str = "PASS"

    # Config
    system_info: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "overall_status": self.overall_status,
            "subsystem_pass_rate": round(self.subsystem_pass_rate, 2),
            "total_subsystems": self.total_subsystems,
            "passed_subsystems": self.passed_subsystems,
            "failed_subsystems": self.failed_subsystems,
            "subsystem_results": self.subsystem_results,
            "pipeline_a": self.pipeline_a_result,
            "pipeline_b": self.pipeline_b_result,
            "integration": self.integration_report,
            "stress_tests": self.stress_reports,
            "failure_tests": self.failure_reports,
            "benchmarks": self.benchmarks,
            "system_info": self.system_info,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)

    def to_markdown(self) -> str:
        """Generate markdown validation report."""
        lines: list[str] = []
        lines.append("# System Validation Report")
        lines.append(f"**Timestamp:** {self.timestamp.isoformat()}")
        lines.append(f"**Status:** {self.overall_status}")
        lines.append(f"**Subsystem Pass Rate:** {self.subsystem_pass_rate:.1f}%")
        lines.append("")

        # Subsystem results
        lines.append("## Subsystem Validation")
        lines.append("| Subsystem | Status | Tests Passed | Tests Failed |")
        lines.append("|-----------|--------|-------------|-------------|")
        for r in self.subsystem_results:
            lines.append(f"| {r.get('subsystem', '?')} | {r.get('status', '?')} | "
                         f"{r.get('tests_passed', 0)} | {r.get('tests_failed', 0)} |")
        lines.append("")

        # Pipeline results
        lines.append("## Pipeline Validation")
        for name, result in [("Pipeline A", self.pipeline_a_result),
                              ("Pipeline B", self.pipeline_b_result)]:
            lines.append(f"### {name}")
            lines.append(f"- **Status:** {'PASS' if result.get('success') else 'FAIL'}")
            lines.append(f"- **Stages:** {result.get('stages_passed', 0)}/{result.get('stages_total', 0)}")
            if result.get('errors'):
                lines.append(f"- **Errors:** {result['errors']}")
            lines.append("")

        # Integration
        lines.append("## Integration Tests")
        ir = self.integration_report
        lines.append(f"- **Total:** {ir.get('total_tests', 0)}")
        lines.append(f"- **Passed:** {ir.get('passed', 0)}")
        lines.append(f"- **Failed:** {ir.get('failed', 0)}")
        lines.append(f"- **Success Rate:** {ir.get('success_rate', 0)}%")
        lines.append("")

        # Stress tests
        lines.append("## Stress Tests")
        lines.append("| Symbols | Duration (s) | Ops/sec | Avg Lat (ms) | P95 Lat (ms) | Errors |")
        lines.append("|---------|-------------|---------|-------------|-------------|--------|")
        for s in self.stress_reports:
            lines.append(f"| {s.get('symbols', 0)} | {s.get('duration_sec', 0):.2f} | "
                         f"{s.get('ops_per_sec', 0):.1f} | {s.get('avg_latency_ms', 0):.2f} | "
                         f"{s.get('p95_latency_ms', 0):.2f} | {s.get('errors', 0)} |")
        lines.append("")

        # Failure tests
        lines.append("## Failure Recovery Tests")
        lines.append("| Scenario | Recovered | Data Loss | Error |")
        lines.append("|----------|-----------|-----------|-------|")
        for f in self.failure_reports:
            lines.append(f"| {f.get('scenario', '?')} | {f.get('recovered', False)} | "
                         f"{f.get('data_loss', False)} | {f.get('error_message', '')[:50]} |")
        lines.append("")

        # Benchmarks
        lines.append("## Benchmarks")
        lines.append("| Component | Operation | Trials | Avg (ms) | Min (ms) | Max (ms) |")
        lines.append("|-----------|-----------|--------|----------|----------|----------|")
        for b in self.benchmarks:
            lines.append(f"| {b.get('component', '?')} | {b.get('operation', '?')} | "
                         f"{b.get('trials', 0)} | {b.get('avg_time_ms', 0):.4f} | "
                         f"{b.get('min_time_ms', 0):.4f} | {b.get('max_time_ms', 0):.4f} |")
        lines.append("")

        return "\n".join(lines)


class ReportExporter:
    """Exports validation reports to files."""

    @staticmethod
    def to_json(report: ValidationReport, path: str) -> None:
        with open(path, "w") as f:
            f.write(report.to_json())

    @staticmethod
    def to_markdown(report: ValidationReport, path: str) -> None:
        with open(path, "w") as f:
            f.write(report.to_markdown())

    @staticmethod
    def to_csv(report: ValidationReport, path: str) -> None:
        """Export benchmark data as CSV."""
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Component", "Operation", "Trials", "Avg_ms", "Min_ms", "Max_ms"])
            for b in report.benchmarks:
                writer.writerow([
                    b.get("component", ""),
                    b.get("operation", ""),
                    b.get("trials", 0),
                    b.get("avg_time_ms", 0),
                    b.get("min_time_ms", 0),
                    b.get("max_time_ms", 0),
                ])
