"""System Validation Layer — Phase 6.0.

Validates the complete trading pipeline end-to-end.
No new trading features. System validation only.
"""
from __future__ import annotations

from crypto_trader.application.system_validation.test_datasets import (
    TestDatasets,
    deterministic_ohlcv,
    synthetic_ohlcv_generator,
)
from crypto_trader.application.system_validation.fixtures import (
    MockMarketDataService,
    create_mock_engines,
    make_mock_signal,
)
from crypto_trader.application.system_validation.pipeline_validator import (
    PipelineAValidator,
    PipelineBValidator,
    PipelineResult,
)
from crypto_trader.application.system_validation.system_validator import (
    SystemValidator,
    ValidationResult,
    SubsystemStatus,
)
from crypto_trader.application.system_validation.integration_runner import (
    IntegrationRunner,
    IntegrationReport,
)
from crypto_trader.application.system_validation.stress_runner import (
    StressRunner,
    StressReport,
)
from crypto_trader.application.system_validation.failure_runner import (
    FailureRunner,
    FailureReport,
    FailureScenario,
)
from crypto_trader.application.system_validation.benchmark_runner import (
    BenchmarkRunner,
    BenchmarkReport,
)
from crypto_trader.application.system_validation.performance_metrics import (
    PerformanceMetrics,
    LatencyProfiler,
    MemoryProfiler,
)
from crypto_trader.application.system_validation.latency_profiler import (
    LatencyProfiler as StandaloneLatencyProfiler,
)
from crypto_trader.application.system_validation.memory_profiler import (
    MemoryProfiler as StandaloneMemoryProfiler,
)
from crypto_trader.application.system_validation.health_dashboard import (
    HealthDashboard,
)
from crypto_trader.application.system_validation.validation_report import (
    ValidationReport,
    ReportExporter,
)

__all__ = [
    "TestDatasets",
    "deterministic_ohlcv",
    "synthetic_ohlcv_generator",
    "MockMarketDataService",
    "create_mock_engines",
    "make_mock_signal",
    "PipelineAValidator",
    "PipelineBValidator",
    "PipelineResult",
    "SystemValidator",
    "ValidationResult",
    "SubsystemStatus",
    "IntegrationRunner",
    "IntegrationReport",
    "StressRunner",
    "StressReport",
    "FailureRunner",
    "FailureReport",
    "FailureScenario",
    "BenchmarkRunner",
    "BenchmarkReport",
    "PerformanceMetrics",
    "LatencyProfiler",
    "MemoryProfiler",
    "StandaloneLatencyProfiler",
    "StandaloneMemoryProfiler",
    "HealthDashboard",
    "ValidationReport",
    "ReportExporter",
]
