"""Application (use case) layer.

Coordinates domain operations by:
1. Accepting input from the interfaces layer
2. Orchestrating domain entities and services
3. Persisting through repository ports
4. Publishing domain events
5. Returning DTOs/results to the interfaces layer

This layer has no knowledge of HTTP, databases, or external services.
It depends only on the domain layer and abstraction ports.
"""

from crypto_trader.application.common import (
    ApplicationService,
    UseCase,
    DTO,
)
