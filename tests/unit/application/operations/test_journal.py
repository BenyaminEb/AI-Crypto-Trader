"""Tests for ExecutionJournal and AuditLog."""
from __future__ import annotations

from crypto_trader.application.operations.journal import (
    AuditLog,
    ExecutionJournal,
)


class TestExecutionJournal:
    def test_record_and_get_entries(self) -> None:
        journal = ExecutionJournal()
        journal.record({"event": "order_submitted", "order_id": "ord-1"})
        entries = journal.get_entries()
        assert len(entries) == 1
        assert entries[0]["event"] == "order_submitted"
        assert "journal_id" in entries[0]
        assert "timestamp" in entries[0]

    def test_get_entries_by_order(self) -> None:
        journal = ExecutionJournal()
        journal.record({"order_id": "ord-1", "event": "submitted"})
        journal.record({"order_id": "ord-2", "event": "submitted"})
        journal.record({"order_id": "ord-1", "event": "filled"})
        entries = journal.get_entries_by_order("ord-1")
        assert len(entries) == 2

    def test_get_entries_limit(self) -> None:
        journal = ExecutionJournal()
        for i in range(10):
            journal.record({"i": i})
        entries = journal.get_entries(limit=3)
        assert len(entries) == 3


class TestAuditLog:
    def test_log_and_query(self) -> None:
        log = AuditLog()
        log.log("CREATE_ORDER", "user-1", "orders/ord-1", {"symbol": "BTC/USDT"})
        log.log("CANCEL_ORDER", "user-1", "orders/ord-2")
        log.log("CREATE_ORDER", "user-2", "orders/ord-3")

        results = log.query(action="CREATE_ORDER")
        assert len(results) == 2

        results = log.query(actor="user-1")
        assert len(results) == 2

        results = log.query(action="CREATE_ORDER", actor="user-1")
        assert len(results) == 1

    def test_query_with_limit(self) -> None:
        log = AuditLog()
        for i in range(10):
            log.log("ACTION", "user", f"resource-{i}")
        results = log.query(limit=3)
        assert len(results) == 3

    def test_query_no_filters(self) -> None:
        log = AuditLog()
        log.log("A", "u1", "r1")
        log.log("B", "u2", "r2")
        results = log.query()
        assert len(results) == 2
