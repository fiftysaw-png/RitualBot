import logging
from datetime import date, timedelta

from aiogram import Bot

from bot.config import settings
from bot.keyboards.orders import staff_order_notify_kb
from bot.keyboards.shop import shop_order_reply_kb
from bot.utils.order_status import format_installation_datetime
from bot.utils.time import tomsk_now
from database.repositories import OrderRequestRepository, UserRepository
from database.session import async_session

logger = logging.getLogger(__name__)

_last_run_date: date | None = None
_last_export_week: tuple[int, int] | None = None  # (year, week)


async def run_scheduled_jobs(bot: Bot) -> None:
    """Вызывается раз в час.

    В заданный час — напоминания и еженедельный отчёт.
    """
    global _last_run_date, _last_export_week

    now = tomsk_now()
    today = now.date()

    if now.hour != settings.scheduler_hour:
        return

    if _last_run_date == today:
        return
    _last_run_date = today

    logger.info("Running daily scheduled jobs")
    await _send_installation_reminders(bot, today)
    await _send_stale_order_reminders(bot)

    week_key = (today.year, today.isocalendar()[1])
    if (
        today.weekday() == settings.export_weekday
        and _last_export_week != week_key
    ):
        _last_export_week = week_key
        await _send_weekly_export(bot)


async def _send_installation_reminders(bot: Bot, today: date) -> None:
    tomorrow = today + timedelta(days=1)
    async with async_session() as session:
        repo = OrderRequestRepository(session)
        orders = await repo.orders_installation_on(tomorrow)
        staff_ids = await UserRepository(session).list_staff_telegram_ids()

        for order in orders:
            if order.client_install_reminder_for == tomorrow:
                continue
            inst_d, inst_t = format_installation_datetime(order)
            try:
                await bot.send_message(
                    order.user.telegram_id,
                    (
                        f"🔔 <b>Напоминание</b>\n\n"
                        f"Завтра ({inst_d}{inst_t}) запланирована установка "
                        f"по заявке №{order.id}.\n"
                        f"Если планы изменились — напишите менеджеру."
                    ),
                    parse_mode="HTML",
                    reply_markup=shop_order_reply_kb(order.id),
                )
                order.client_install_reminder_for = tomorrow
            except Exception as e:
                logger.warning(
                    "Client reminder failed for order %s: %s", order.id, e
                )

        if orders:
            lines = [
                f"📅 <b>Установки на завтра "
                f"({tomorrow.strftime('%d.%m.%Y')})</b>\n"
            ]
            for o in orders:
                inst_d, inst_t = format_installation_datetime(o)
                name = o.user.shopper_name or o.user.full_name or "Клиент"
                lines.append(f"• №{o.id} — {inst_d}{inst_t} — {name}")
            staff_text = "\n".join(lines)
            markup = (
                staff_order_notify_kb(orders[0].id)
                if len(orders) == 1
                else None
            )
            for tg_id in set(staff_ids):
                try:
                    await bot.send_message(
                        tg_id,
                        staff_text,
                        parse_mode="HTML",
                        reply_markup=markup,
                    )
                except Exception as e:
                    logger.warning(
                        "Staff install reminder failed %s: %s", tg_id, e
                    )

        await session.commit()


async def _send_stale_order_reminders(bot: Bot) -> None:
    async with async_session() as session:
        stale = await OrderRequestRepository(session).orders_stale_for_staff(
            hours=24
        )
        if not stale:
            return
        staff_ids = await UserRepository(session).list_staff_telegram_ids()
        lines = ["⚠️ <b>Заявки без ответа более 24 ч</b>\n"]
        for o in stale[:10]:
            name = o.user.shopper_name or o.user.full_name or "Клиент"
            lines.append(f"• №{o.id} — {name}")
        text = "\n".join(lines)
        markup = staff_order_notify_kb(stale[0].id)
        for tg_id in set(staff_ids):
            try:
                await bot.send_message(
                    tg_id, text, parse_mode="HTML", reply_markup=markup
                )
            except Exception as e:
                logger.warning("Stale reminder failed %s: %s", tg_id, e)


async def _send_weekly_export(bot: Bot) -> None:
    from bot.services.export import build_weekly_report

    try:
        document = await build_weekly_report()
        await bot.send_document(
            settings.admin_telegram_id,
            document,
            caption="📊 Еженедельный отчёт Ritual Bot",
        )
        logger.info("Weekly export sent to admin")
    except Exception as e:
        logger.exception("Weekly export failed: %s", e)
        try:
            await bot.send_message(
                settings.admin_telegram_id,
                f"❌ Не удалось сформировать еженедельный отчёт: {e}",
            )
        except Exception:
            pass
