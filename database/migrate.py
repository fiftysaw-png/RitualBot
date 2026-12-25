"""Применяет изменения схемы к уже существующей БД.

create_all новые таблицы не дополняет.
"""

import logging

from sqlalchemy import text

from database.session import engine

logger = logging.getLogger(__name__)

USER_COLUMNS: list[tuple[str, str]] = [
    ("shopper_name", "VARCHAR(128)"),
    ("shopper_phone", "VARCHAR(10)"),
    ("shopper_address", "VARCHAR(256)"),
    ("shopper_notes", "TEXT"),
    ("profile_completed", "BOOLEAN NOT NULL DEFAULT FALSE"),
]

ORDER_STATUS_RENAMES = (
    ("installation_scheduled", "INSTALLATION_SCHEDULED"),
    ("no_installation", "NO_INSTALLATION"),
)

ORDER_STATUS_ADD = ("INSTALLATION_SCHEDULED", "NO_INSTALLATION")


async def _enum_label_exists(conn, type_name: str, label: str) -> bool:
    result = await conn.execute(
        text(
            """
            SELECT 1 FROM pg_enum e
            JOIN pg_type t ON e.enumtypid = t.oid
            WHERE t.typname = :type_name AND e.enumlabel = :label
            """
        ),
        {"type_name": type_name, "label": label},
    )
    return result.scalar() is not None


async def _ensure_order_status_enums(conn) -> None:
    """Идемпотентно: переименование lowercase и добавление новых статусов."""
    for old, new in ORDER_STATUS_RENAMES:
        has_old = await _enum_label_exists(conn, "orderrequeststatus", old)
        has_new = await _enum_label_exists(conn, "orderrequeststatus", new)
        if has_old and not has_new:
            await conn.execute(
                text(
                    f"ALTER TYPE orderrequeststatus "
                    f"RENAME VALUE '{old}' TO '{new}'"
                )
            )
            logger.info(
                "Migration: rename orderrequeststatus %s -> %s", old, new
            )
        else:
            logger.info(
                "Migration: skip rename %s -> %s (old=%s, new=%s)",
                old,
                new,
                has_old,
                has_new,
            )

    for value in ORDER_STATUS_ADD:
        if not await _enum_label_exists(conn, "orderrequeststatus", value):
            await conn.execute(
                text(f"ALTER TYPE orderrequeststatus ADD VALUE '{value}'")
            )
            logger.info("Migration: orderrequeststatus.%s", value)
        else:
            logger.info(
                "Migration: orderrequeststatus.%s already exists", value
            )


async def run_migrations() -> None:
    async with engine.begin() as conn:
        for column, col_type in USER_COLUMNS:
            await conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                    f"{column} {col_type}"
                )
            )
            logger.info("Migration: users.%s", column)

        await conn.execute(
            text(
                """
                DO $$ BEGIN
                    CREATE TYPE orderrequeststatus AS ENUM (
                        'pending', 'in_progress', 'completed', 'cancelled'
                    );
                EXCEPTION
                    WHEN duplicate_object THEN NULL;
                END $$;
                """
            )
        )
        logger.info("Migration: enum orderrequeststatus")

        await conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS order_messages (
                    id SERIAL PRIMARY KEY,
                    order_request_id INTEGER NOT NULL
                        REFERENCES order_requests(id),
                    sender_id INTEGER NOT NULL REFERENCES users(id),
                    text TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        )
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS "
                "ix_order_messages_order_request_id "
                "ON order_messages (order_request_id)"
            )
        )
        logger.info("Migration: order_messages")

        await _ensure_order_status_enums(conn)

        order_columns: list[tuple[str, str]] = [
            ("installation_date", "DATE"),
            ("installation_time", "VARCHAR(16)"),
            ("client_install_reminder_for", "DATE"),
        ]
        for column, col_type in order_columns:
            await conn.execute(
                text(
                    "ALTER TABLE order_requests ADD COLUMN IF NOT EXISTS "
                    f"{column} {col_type}"
                )
            )
            logger.info("Migration: order_requests.%s", column)
