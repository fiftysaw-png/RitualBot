from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Category

DEFAULT_CATEGORIES = [
    ("Памятники", 1),
    ("Оградки", 2),
    ("Венки", 3),
    ("Таблички", 4),
    ("Аксессуары", 5),
]


async def seed_categories(session: AsyncSession) -> None:
    result = await session.execute(select(Category).limit(1))
    if result.scalar_one_or_none():
        return
    for name, order in DEFAULT_CATEGORIES:
        session.add(Category(name=name, sort_order=order))
    await session.commit()
