"""WindowGenerator — creates rolling train/test splits for walk-forward analysis."""
from __future__ import annotations

from datetime import datetime, timedelta

from crypto_trader.application.walkforward.base import WalkForwardWindow


class WindowGenerator:
    """Generates rolling walk-forward windows."""

    @staticmethod
    def generate(
        start_date: datetime,
        end_date: datetime,
        train_duration_days: int = 90,
        test_duration_days: int = 30,
        step_days: int = 30,
    ) -> list[WalkForwardWindow]:
        """Generate rolling train/test windows.

        Example: train=90d, test=30d, step=30d
        Window 1: train [Jan-Apr], test [Apr-May]
        Window 2: train [Feb-May], test [May-Jun]
        ...
        """
        windows: list[WalkForwardWindow] = []
        current = start_date
        idx = 0

        while (
            current
            + timedelta(days=train_duration_days + test_duration_days)
            <= end_date
        ):
            train_start = current
            train_end = current + timedelta(days=train_duration_days)
            test_start = train_end
            test_end = train_end + timedelta(days=test_duration_days)

            windows.append(
                WalkForwardWindow(
                    train_start=train_start,
                    train_end=train_end,
                    test_start=test_start,
                    test_end=test_end,
                    window_index=idx,
                )
            )

            current += timedelta(days=step_days)
            idx += 1

        return windows
