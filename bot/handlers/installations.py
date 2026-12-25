from datetime import date, timedelta

from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.filters.role import RoleFilter
from bot.utils.formatters import (
    format_order_installation_calendar,
    format_sale_installation,
)
from bot.utils.time import tomsk_today
from database.enums import UserRole
from database.repositories import OrderRequestRepository, SaleRepository
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()
router.message.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))
router.callback_query.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))

CAL = "cal"


def _calendar_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Сегодня", callback_data=f"{CAL}:today"
                ),
                InlineKeyboardButton(
                    text="Завтра", callback_data=f"{CAL}:tomorrow"
                ),
            ],
            [InlineKeyboardButton(text="7 дней", callback_data=f"{CAL}:week")],
        ]
    )


async def _render_calendar(
    session: AsyncSession, from_d: date, to_d: date, title: str
) -> str:
    order_repo = OrderRequestRepository(session)
    orders = await order_repo.list_installations_between(from_d, to_d)
    sales = await SaleRepository(session).upcoming_installations(
        from_date=from_d
    )
    sales = [
        s for s in sales if s.installation_date and s.installation_date <= to_d
    ]

    parts = [
        format_order_installation_calendar(orders, title=f"{title} (заявки)")
    ]
    if sales:
        parts.append("<b>Продажи с установкой:</b>")
        for s in sales:
            parts.append(format_sale_installation(s))
    elif not orders:
        return f"<b>{title}</b>\n\nНет запланированных установок."

    return "\n\n".join(parts)


@router.message(F.text == "📅 Установки")
async def installations_menu(message: Message, session: AsyncSession):
    today = tomsk_today()
    text = await _render_calendar(
        session, today, today + timedelta(days=7), "Ближайшие 7 дней"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=_calendar_kb())


@router.callback_query(F.data.startswith(f"{CAL}:"))
async def installations_filter(callback: CallbackQuery, session: AsyncSession):
    mode = callback.data.split(":")[-1]
    today = tomsk_today()
    if mode == "today":
        from_d, to_d, title = today, today, "Сегодня"
    elif mode == "tomorrow":
        from_d = to_d = today + timedelta(days=1)
        title = "Завтра"
    else:
        from_d, to_d, title = today, today + timedelta(days=7), "7 дней"

    text = await _render_calendar(session, from_d, to_d, title)
    await callback.message.edit_text(
        text, parse_mode="HTML", reply_markup=_calendar_kb()
    )
    await callback.answer()
