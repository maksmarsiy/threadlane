"""Выполнить миграции с конфигурацией приложения или переданным соединением."""

from alembic import context
from sqlalchemy import Connection

from app.core.config import Settings
from app.db.models import Base
from app.db.session import create_database_engine


def run_online(connection: Connection) -> None:
    """Применить миграции в транзакции PostgreSQL."""
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        compare_server_default=True,
        autogenerate_plugins=[
            "alembic.autogenerate.*",
            "alembic.ext.checkconstraint_byname",
        ],
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql", literal_binds=True, target_metadata=Base.metadata
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_online(connection)
    else:
        engine = create_database_engine(Settings())
        try:
            with engine.connect() as connection:
                run_online(connection)
        finally:
            engine.dispose()
