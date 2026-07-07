"""IntegrationRunner — runs integration tests across all subsystems.

Tests all combinations of components together.
Verifies data flows correctly between each layer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class IntegrationReport:
    """Report of all integration tests."""
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    results: list[dict[str, Any]] = field(default_factory=list)
    duration_seconds: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_tests": self.total_tests,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "success_rate": round(self.passed / self.total_tests * 100, 2) if self.total_tests > 0 else 0.0,
            "duration_seconds": self.duration_seconds,
        }


class IntegrationRunner:
    """Runs integration tests across all subsystem pairs.

    Tests data flow between every pair of connected components.
    """

    def __init__(self) -> None:
        self._tests: list[dict[str, Any]] = []

    def add_test(
        self,
        name: str,
        test_fn: Any,
        description: str = "",
    ) -> None:
        """Register an integration test."""
        self._tests.append({
            "name": name,
            "fn": test_fn,
            "description": description,
        })

    async def run_all(self) -> IntegrationReport:
        """Run all registered integration tests."""
        report = IntegrationReport()
        report.total_tests = len(self._tests)

        for t in self._tests:
            try:
                result = await t["fn"]()
                report.passed += 1
                report.results.append({
                    "name": t["name"],
                    "status": "PASS",
                    "detail": str(result) if result else "",
                })
            except Exception as e:
                report.failed += 1
                report.results.append({
                    "name": t["name"],
                    "status": "FAIL",
                    "detail": str(e),
                })

        return report

    @property
    def test_count(self) -> int:
        return len(self._tests)
