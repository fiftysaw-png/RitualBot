"""Томское время для календаря, уведомлений и отображения дат."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

TOMSK_TZ = ZoneInfo("Asia/Tomsk")


def tomsk_now() -> datetime:
    return datetime.now(TOMSK_TZ)


def tomsk_today() -> date:
    return tomsk_now().date()


def to_tomsk(value: datetime) -> datetime:
    """Переводит время БД в Томск; даты без tzinfo считаются UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(TOMSK_TZ)


def format_datetime(
    value: datetime, fmt: str = "%d.%m.%Y %H:%M"
) -> str:
    return to_tomsk(value).strftime(fmt)
