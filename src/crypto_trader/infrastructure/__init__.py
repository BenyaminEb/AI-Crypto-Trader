"""Infrastructure layer.

Implements the ports/interfaces defined in the domain layer.
Contains concrete implementations for:
- Database persistence (SQLAlchemy repositories, UoW)
- Redis caching and pub/sub
- External exchange API adapters
- Message bus (in-process + Redis)
- Logging infrastructure
- Serialization (DTOs, events)
"""
