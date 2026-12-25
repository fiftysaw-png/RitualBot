from aiogram import Router

from aiogram.filters import Command

from aiogram.types import Message


from bot.filters.role import RoleFilter

from bot.keyboards.admin import admin_back_kb

from bot.utils.formatters import format_money

from database.enums import UserRole

from database.repositories import ProductRepository, SaleRepository

from sqlalchemy.ext.asyncio import AsyncSession


router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN))


async def build_stats_text(session: AsyncSession) -> str:

    stats = await SaleRepository(session).stats_summary()

    low = await ProductRepository(session).low_stock()

    lines = [
        "<b>📊 Статистика продаж</b>",
        f"Всего продаж: {stats['total_count']}",
        f"Выручка: {format_money(stats['total_revenue'])}",
        "",
        "<b>Популярные товары:</b>",
    ]

    if stats["popular"]:
        for name, cnt in stats["popular"]:
            lines.append(f"• {name} — {cnt} продаж")

    else:
        lines.append("Пока нет данных.")

    lines.append("")

    lines.append("<b>⚠️ Низкий остаток (≤3):</b>")

    if low:
        for p in low:
            lines.append(
                f"• {p.name} ({p.category.name}): {p.stock_quantity} шт."
            )

    else:
        lines.append("Все позиции в норме.")

    return "\n".join(lines)


@router.message(Command("stats"))
async def cmd_stats(message: Message, session: AsyncSession):
    text = await build_stats_text(session)
    await message.answer(text, parse_mode="HTML", reply_markup=admin_back_kb())
