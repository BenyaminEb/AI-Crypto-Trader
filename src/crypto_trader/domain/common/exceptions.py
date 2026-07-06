"""Domain exceptions.

All domain-level exceptions derive from DomainError to ensure
clean separation between domain, application, and infrastructure concerns.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base exception for all domain errors."""

    def __init__(self, message: str, code: str | None = None) -> None:
        self.code = code
        super().__init__(message)


class EntityNotFoundError(DomainError):
    """Raised when a domain entity cannot be found."""

    def __init__(self, entity_type: str, entity_id: str) -> None:
        self.entity_type = entity_type
        self.entity_id = entity_id
        super().__init__(
            message=f"{entity_type} with id '{entity_id}' not found",
            code="ENTITY_NOT_FOUND",
        )


class DomainValidationError(DomainError):
    """Raised when domain validation fails."""

    def __init__(self, message: str, field: str | None = None) -> None:
        self.field = field
        super().__init__(message=message, code="VALIDATION_ERROR")


class BusinessRuleViolationError(DomainError):
    """Raised when a business rule is violated."""

    def __init__(self, rule: str, detail: str | None = None) -> None:
        self.rule = rule
        message = f"Business rule violated: {rule}"
        if detail:
            message += f" — {detail}"
        super().__init__(message=message, code="BUSINESS_RULE_VIOLATION")
