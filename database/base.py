import enum

from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def pg_enum(enum_cls: type[enum.Enum]) -> SAEnum:
    """Совместимость с PostgreSQL enum, созданными SQLAlchemy.

    Имена: ADMIN, PENDING.
    """
    return SAEnum(enum_cls, native_enum=True)
