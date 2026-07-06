"""Dependency injection container.

Wires together all application dependencies using
dependency-injector for clean IoC configuration.
"""

from __future__ import annotations

from dependency_injector import containers, providers

from crypto_trader.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork


class ApplicationContainer(containers.DeclarativeContainer):
    """IoC container for the entire application.

    Manages the lifecycle of all service and infrastructure
    instances. Supports override for testing.
    """

    # ── Infrastructure ───────────────────────────────────────────
    event_publisher = providers.Singleton(
        "crypto_trader.infrastructure.message_bus.event_publisher.EventPublisher"
    )

    uow = providers.Factory(
        SqlAlchemyUnitOfWork,
        event_publisher=event_publisher,
    )

    # ── Services ─────────────────────────────────────────────────
    market_query_service = providers.Factory(
        "crypto_trader.application.market.services.MarketQueryService",
        market_repository=providers.Callable(
            lambda uow: uow.market_repository,
            uow=uow,
        ),
    )

    market_command_service = providers.Factory(
        "crypto_trader.application.market.services.MarketCommandService",
        market_repository=providers.Callable(
            lambda uow: uow.market_repository,
            uow=uow,
        ),
    )

    trading_query_service = providers.Factory(
        "crypto_trader.application.trading.services.TradingQueryService",
        trading_repository=providers.Callable(
            lambda uow: uow.trading_repository,
            uow=uow,
        ),
    )

    trading_command_service = providers.Factory(
        "crypto_trader.application.trading.services.TradingCommandService",
        uow=uow,
        trading_repository=providers.Callable(
            lambda uow: uow.trading_repository,
            uow=uow,
        ),
    )

    portfolio_query_service = providers.Factory(
        "crypto_trader.application.portfolio.services.PortfolioQueryService",
        portfolio_repository=providers.Callable(
            lambda uow: uow.portfolio_repository,
            uow=uow,
        ),
    )

    portfolio_command_service = providers.Factory(
        "crypto_trader.application.portfolio.services.PortfolioCommandService",
        uow=uow,
        portfolio_repository=providers.Callable(
            lambda uow: uow.portfolio_repository,
            uow=uow,
        ),
    )

    account_query_service = providers.Factory(
        "crypto_trader.application.account.services.AccountQueryService",
        account_repository=providers.Callable(
            lambda uow: uow.account_repository,
            uow=uow,
        ),
    )

    account_command_service = providers.Factory(
        "crypto_trader.application.account.services.AccountCommandService",
        uow=uow,
        account_repository=providers.Callable(
            lambda uow: uow.account_repository,
            uow=uow,
        ),
    )


# Global container instance
container = ApplicationContainer()
