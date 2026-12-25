from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.filters.role import RoleFilter
from bot.keyboards.common import cancel_kb, main_menu
from bot.keyboards.shop import shop_order_reply_kb
from bot.keyboards.orders import (
    staff_order_chat_kb,
    staff_order_detail_kb,
    staff_orders_list_kb,
)
from bot.states import (
    OrderChatForm,
    OrderInstallationForm,
    OrderNotesForm,
    OrderSearchForm,
)
from bot.utils.notifications import (
    notify_client_order_status,
)
from bot.utils.formatters import format_order_chat
from bot.utils.order_views import (
    format_order_with_chat,
    order_can_complete,
    order_chat_allowed,
)
from bot.utils.time import format_datetime
from database.enums import OrderRequestStatus, UserRole
from database.repositories import (
    ClientRepository,
    OrderMessageRepository,
    OrderRequestRepository,
    SaleRepository,
)
from database.models import User
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()
router.message.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))
router.callback_query.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))

ORDERS_PAGE_SIZE = 5
PREFIX = "ord"


@router.message(F.text == "📋 Заявки")
async def orders_menu(message: Message, session: AsyncSession):
    pending = await OrderRequestRepository(session).count_pending()
    header = f"📋 <b>Заявки клиентов</b>\n\nАктивных: {pending}\n\n"
    text, markup, _ = await _build_list_page(session, 0)
    await message.answer(header + text, parse_mode="HTML", reply_markup=markup)


async def _build_list_page(
    session: AsyncSession, page: int
) -> tuple[str, object, int]:
    repo = OrderRequestRepository(session)
    total = await repo.count_pending()
    total_pages = max(1, (total + ORDERS_PAGE_SIZE - 1) // ORDERS_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    orders = await repo.list_pending(
        offset=page * ORDERS_PAGE_SIZE, limit=ORDERS_PAGE_SIZE
    )
    if not orders:
        return (
            "Нет активных заявок.",
            staff_orders_list_kb([], 0, 1),
            total_pages,
        )
    lines = []
    for o in orders:
        name = o.user.shopper_name or o.user.full_name or "Клиент"
        lines.append(
            f"№{o.id} — {name} — {format_datetime(o.created_at)}"
        )
    return (
        "\n".join(lines),
        staff_orders_list_kb(orders, page, total_pages),
        total_pages,
    )


@router.callback_query(F.data.startswith(f"{PREFIX}:list:"))
async def orders_list_page(callback: CallbackQuery, session: AsyncSession):
    page = int(callback.data.split(":")[-1])
    text, markup, _ = await _build_list_page(session, page)
    await callback.message.edit_text(
        f"📋 <b>Заявки клиентов</b>\n\n{text}",
        parse_mode="HTML",
        reply_markup=markup,
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:view:"))
async def orders_view(callback: CallbackQuery, session: AsyncSession):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).get(order_id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        format_order_with_chat(order, for_staff=True),
        parse_mode="HTML",
        reply_markup=staff_order_detail_kb(order),
    )
    await callback.answer()


async def _staff_start_chat(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    order_id: int,
) -> None:
    order = await OrderRequestRepository(session).get(order_id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    if not order_chat_allowed(order):
        await callback.answer("Заявка закрыта для переписки", show_alert=True)
        return
    await state.set_state(OrderChatForm.message)
    await state.update_data(chat_order_id=order_id)
    await callback.message.answer(
        f"Напишите сообщение по заявке №{order_id} (видят все менеджеры):",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:chat:"))
async def orders_chat_view(
    callback: CallbackQuery, session: AsyncSession
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).get(order_id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        f"📋 <b>Заявка №{order_id}</b>\n\n"
        + format_order_chat(order.messages or [], for_staff=True),
        parse_mode="HTML",
        reply_markup=staff_order_chat_kb(order),
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:take:"))
async def orders_take(
    callback: CallbackQuery, session: AsyncSession, db_user: User, bot: Bot
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).assign(order_id, db_user.id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    await notify_client_order_status(bot, order)
    await callback.message.edit_text(
        format_order_with_chat(order, for_staff=True),
        parse_mode="HTML",
        reply_markup=staff_order_detail_kb(order),
    )
    await callback.answer("Заявка взята в работу")


@router.callback_query(F.data.startswith(f"{PREFIX}:msg:"))
async def orders_message_start(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    order_id = int(callback.data.split(":")[-1])
    await _staff_start_chat(callback, state, session, order_id)


@router.message(OrderChatForm.message, F.text != "❌ Отмена")
async def orders_message_send(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
):
    data = await state.get_data()
    order_id = data.get("chat_order_id")
    order = await OrderRequestRepository(session).get(order_id)
    if not order or not order_chat_allowed(order):
        await state.clear()
        await message.answer("Заявка не найдена или закрыта.")
        return
    if order.status == OrderRequestStatus.PENDING:
        await OrderRequestRepository(session).assign(order_id, db_user.id)
    await OrderMessageRepository(session).add(
        order_id, db_user.id, message.text
    )
    staff_name = db_user.full_name or db_user.username or "Менеджер"
    text = (
        f"💬 <b>Сообщение по заявке №{order_id}</b> от {staff_name}:\n\n"
        f"{message.text}"
    )
    try:
        await bot.send_message(
            order.user.telegram_id,
            text,
            parse_mode="HTML",
            reply_markup=shop_order_reply_kb(order_id),
        )
        await message.answer(
            "✅ Сообщение сохранено и отправлено клиенту.",
            reply_markup=main_menu(db_user.role),
        )
    except Exception:
        await message.answer(
            "Сообщение сохранено, но клиенту не доставлено "
            "(возможно, бот заблокирован).",
            reply_markup=main_menu(db_user.role),
        )
    await state.clear()


@router.message(OrderChatForm.message, F.text == "❌ Отмена")
async def orders_message_cancel(
    message: Message, state: FSMContext, db_user: User
):
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu(db_user.role))


@router.callback_query(F.data.startswith(f"{PREFIX}:done:"))
async def orders_done(
    callback: CallbackQuery,
    session: AsyncSession,
    db_user: User,
    bot: Bot,
):
    order_id = int(callback.data.split(":")[-1])
    repo = OrderRequestRepository(session)
    order = await repo.get(order_id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    if not order_can_complete(order):
        await callback.answer("Заявка уже закрыта", show_alert=True)
        return

    client = await ClientRepository(session).find_or_create_for_shopper(
        order.user, db_user.id
    )
    ok, err = await SaleRepository(session).create_sales_from_order(
        order, client.id, db_user.id
    )
    if not ok:
        await callback.answer(
            err or "Не удалось оформить продажу", show_alert=True
        )
        return

    order = await repo.set_status(order_id, OrderRequestStatus.COMPLETED)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return

    await notify_client_order_status(bot, order)

    await callback.message.edit_text(
        format_order_with_chat(order, for_staff=True)
        + "\n\n✅ Заявка завершена. Продажи учтены в статистике.",
        parse_mode="HTML",
        reply_markup=staff_order_detail_kb(order),
    )
    await callback.answer("Заявка завершена")


@router.callback_query(F.data.startswith(f"{PREFIX}:cancel:"))
async def orders_cancel(
    callback: CallbackQuery, session: AsyncSession, bot: Bot
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).set_status(
        order_id, OrderRequestStatus.CANCELLED
    )
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    await notify_client_order_status(bot, order)
    await callback.message.edit_text(
        format_order_with_chat(order, for_staff=True)
        + "\n\n❌ Заявка отменена.",
        parse_mode="HTML",
        reply_markup=staff_order_detail_kb(order),
    )
    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:search")
async def orders_search_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(OrderSearchForm.order_id)
    await callback.message.answer(
        "Введите номер заявки (только цифры):",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(OrderSearchForm.order_id, F.text != "❌ Отмена")
async def orders_search_submit(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):
    raw = message.text.strip().lstrip("№").lstrip("#")
    if not raw.isdigit():
        await message.answer("Укажите номер заявки, например: 12")
        return
    order_id = int(raw)
    order = await OrderRequestRepository(session).get(order_id)
    await state.clear()
    if not order:
        await message.answer(
            "Заявка не найдена.", reply_markup=main_menu(db_user.role)
        )
        return
    await message.answer(
        format_order_with_chat(order, for_staff=True),
        parse_mode="HTML",
        reply_markup=staff_order_detail_kb(order),
    )


@router.message(OrderSearchForm.order_id, F.text == "❌ Отмена")
async def orders_search_cancel(
    message: Message, state: FSMContext, db_user: User
):
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu(db_user.role))


@router.callback_query(F.data.startswith(f"{PREFIX}:notes:"))
async def orders_notes_start(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).get(order_id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    await state.set_state(OrderNotesForm.notes)
    await state.update_data(notes_order_id=order_id)
    current = (
        f"\n\nТекущие заметки:\n{order.staff_notes}"
        if order.staff_notes
        else ""
    )
    await callback.message.answer(
        f"Заметки по заявке №{order_id} "
        f"(адрес, ворота, детали установки).{current}\n\n"
        "Отправьте новый текст или «-» чтобы очистить:",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(OrderNotesForm.notes, F.text != "❌ Отмена")
async def orders_notes_save(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):
    data = await state.get_data()
    order_id = data.get("notes_order_id")
    text = None if message.text.strip() == "-" else message.text.strip()
    order = await OrderRequestRepository(session).set_staff_notes(
        order_id, text
    )
    await state.clear()
    if not order:
        await message.answer("Заявка не найдена.")
        return
    await message.answer(
        "✅ Заметки сохранены.",
        reply_markup=main_menu(db_user.role),
    )


@router.message(OrderNotesForm.notes, F.text == "❌ Отмена")
async def orders_notes_cancel(
    message: Message, state: FSMContext, db_user: User
):
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu(db_user.role))


@router.callback_query(F.data.startswith(f"{PREFIX}:no_inst:"))
async def orders_no_install(
    callback: CallbackQuery, session: AsyncSession, bot: Bot, db_user: User
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).set_no_installation(order_id)
    if not order:
        await callback.answer("Не найдена", show_alert=True)
        return
    await notify_client_order_status(bot, order)
    await callback.message.edit_text(
        format_order_with_chat(order, for_staff=True),
        parse_mode="HTML",
        reply_markup=staff_order_detail_kb(order),
    )
    await callback.answer("Отмечено: без установки")


@router.callback_query(F.data.startswith(f"{PREFIX}:inst:"))
async def orders_install_start(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).get(order_id)
    if not order or not order_chat_allowed(order):
        await callback.answer("Заявка закрыта", show_alert=True)
        return
    await state.set_state(OrderInstallationForm.date)
    await state.update_data(inst_order_id=order_id)
    await callback.message.answer(
        f"Дата установки по заявке №{order_id} (ДД.ММ.ГГГГ).\n"
        "Установка согласована с клиентом в переписке.",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(OrderInstallationForm.date, F.text != "❌ Отмена")
async def orders_install_date(message: Message, state: FSMContext):
    try:
        inst_d = datetime.strptime(message.text.strip(), "%d.%m.%Y").date()
    except ValueError:
        await message.answer("Формат: ДД.ММ.ГГГГ")
        return
    await state.update_data(inst_date=inst_d.isoformat())
    await state.set_state(OrderInstallationForm.time)
    await message.answer(
        "Время (например 10:00) или «-» если не согласовано:",
        reply_markup=cancel_kb(),
    )


@router.message(OrderInstallationForm.time, F.text != "❌ Отмена")
async def orders_install_time(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
):
    inst_time = None if message.text.strip() == "-" else message.text.strip()
    data = await state.get_data()
    order_id = data.get("inst_order_id")
    from datetime import date as date_cls

    inst_date = date_cls.fromisoformat(data["inst_date"])
    order = await OrderRequestRepository(session).set_installation(
        order_id, inst_date, inst_time
    )
    await state.clear()
    if not order:
        await message.answer("Заявка не найдена.")
        return
    await notify_client_order_status(bot, order)
    await message.answer(
        "✅ Установка назначена, клиент уведомлён.",
        reply_markup=main_menu(db_user.role),
    )


@router.message(OrderInstallationForm.date, F.text == "❌ Отмена")
@router.message(OrderInstallationForm.time, F.text == "❌ Отмена")
async def orders_install_cancel(
    message: Message, state: FSMContext, db_user: User
):
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu(db_user.role))


@router.callback_query(F.data == f"{PREFIX}:noop")
async def orders_noop(callback: CallbackQuery):
    await callback.answer()
