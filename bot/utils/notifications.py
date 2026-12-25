import logging

from aiogram import Bot

from bot.keyboards.orders import staff_order_notify_kb
from bot.keyboards.shop import shop_order_reply_kb
from bot.utils.formatters import format_order_request
from bot.utils.order_status import client_status_message
from database.models import OrderRequest
from database.repositories import OrderRequestRepository, UserRepository
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def notify_staff_order_chat(
    bot: Bot,
    session: AsyncSession,
    order_id: int,
    *,
    preview: str,
    exclude_telegram_id: int | None = None,
) -> None:
    from bot.keyboards.orders import staff_order_notify_kb

    text = (
        f"💬 <b>Сообщение по заявке №{order_id}</b>\n\n"
        f"{preview[:500]}{'…' if len(preview) > 500 else ''}"
    )
    markup = staff_order_notify_kb(order_id)
    telegram_ids = await UserRepository(session).list_staff_telegram_ids()
    for tg_id in set(telegram_ids):
        if exclude_telegram_id and tg_id == exclude_telegram_id:
            continue
        try:
            await bot.send_message(
                tg_id, text, parse_mode="HTML", reply_markup=markup
            )
        except Exception as e:
            logger.warning("Failed to notify %s: %s", tg_id, e)


async def notify_client_order_status(
    bot: Bot,
    order: OrderRequest,
    *,
    extra: str | None = None,
) -> bool:
    text = client_status_message(order)
    if extra:
        text += f"\n\n{extra}"
    try:
        await bot.send_message(
            order.user.telegram_id,
            text,
            parse_mode="HTML",
            reply_markup=shop_order_reply_kb(order.id),
        )
        return True
    except Exception as e:
        logger.warning(
            "Failed to notify client %s: %s", order.user.telegram_id, e
        )
        return False


async def notify_staff_new_order(
    bot: Bot, session: AsyncSession, order_id: int
) -> None:
    order = await OrderRequestRepository(session).get(order_id)
    if not order:
        return
    text = (
        "🆕 <b>Новая заявка от клиента!</b>\n\n"
        f"{format_order_request(order, for_staff=True)}"
    )
    markup = staff_order_notify_kb(order_id)
    telegram_ids = await UserRepository(session).list_staff_telegram_ids()
    for tg_id in set(telegram_ids):
        try:
            await bot.send_message(
                tg_id, text, parse_mode="HTML", reply_markup=markup
            )
        except Exception as e:
            logger.warning("Failed to notify %s: %s", tg_id, e)
