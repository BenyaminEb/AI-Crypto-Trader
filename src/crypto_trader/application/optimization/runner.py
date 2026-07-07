"""OptimizationRunner — manages and tracks optimization jobs.

Accepts job submissions, delegates to Optimizer, caches results.
"""
from __future__ import annotations

from crypto_trader.application.optimization.base import OptimizationJob, OptimizationReport
from crypto_trader.application.optimization.engine import Optimizer


class OptimizationRunner:
    """Manage lifecycle of optimization jobs."""

    def __init__(self, optimizer: Optimizer) -> None:
        self._optimizer = optimizer
        self._jobs: dict[str, OptimizationJob] = {}
        self._results: dict[str, OptimizationReport] = {}

    async def submit(self, job: OptimizationJob) -> str:
        """Register a job and run it immediately. Returns job_id."""
        self._jobs[job.job_id] = job
        report = await self._optimizer.run(job)
        self._results[job.job_id] = report
        return job.job_id

    async def run_all(self) -> list[OptimizationReport]:
        """Execute all pending jobs."""
        reports: list[OptimizationReport] = []
        for job_id, job in list(self._jobs.items()):
            if job_id not in self._results:
                report = await self._optimizer.run(job)
                self._results[job_id] = report
                reports.append(report)
        return reports

    def get_result(self, job_id: str) -> OptimizationReport | None:
        """Retrieve completed result for a job."""
        return self._results.get(job_id)

    def list_jobs(self) -> list[OptimizationJob]:
        """List all submitted jobs."""
        return list(self._jobs.values())
