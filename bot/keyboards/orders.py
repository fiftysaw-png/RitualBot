from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.enums import OrderRequestStatus
from database.models import OrderRequest


def staff_orders_list_kb(
    orders: list[OrderRequest], page: int, total_pages: int
) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    for o in orders:
        name = (o.user.shopper_name or o.user.full_name or "Клиент")[:20]
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"№{o.id} {name}",
                    callback_data=f"ord:view:{o.id}",
                )
            ]
        )
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="◀️", callback_data=f"ord:list:{page - 1}"
            )
        )
    nav.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{total_pages}", callback_data="ord:noop"
        )
    )
    if page < total_pages - 1:
        nav.append(
            InlineKeyboardButton(
                text="▶️", callback_data=f"ord:list:{page + 1}"
            )
        )
    if nav:
        buttons.append(nav)
    buttons.append(
        [
            InlineKeyboardButton(
                text="🔍 Поиск по №", callback_data="ord:search"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def staff_order_detail_kb(order: OrderRequest) -> InlineKeyboardMarkup:
    from database.enums import ACTIVE_ORDER_STATUSES

    oid = order.id
    buttons: list[list[InlineKeyboardButton]] = []
    if order.status == OrderRequestStatus.PENDING:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✋ Взять в работу", callback_data=f"ord:take:{oid}"
                )
            ]
        )
    buttons.append(
        [
            InlineKeyboardButton(
                text="💬 Переписка", callback_data=f"ord:chat:{oid}"
            )
        ]
    )
    if order.status in ACTIVE_ORDER_STATUSES:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✉️ Ответить клиенту", callback_data=f"ord:msg:{oid}"
                )
            ]
        )
        if order.status in (
            OrderRequestStatus.IN_PROGRESS,
            OrderRequestStatus.INSTALLATION_SCHEDULED,
        ):
            buttons.append(
                [
                    InlineKeyboardButton(
                        text="📅 Назначить установку",
                        callback_data=f"ord:inst:{oid}",
                    ),
                    InlineKeyboardButton(
                        text="📦 Без установки",
                        callback_data=f"ord:no_inst:{oid}",
                    ),
                ]
            )
        buttons.append(
            [
                InlineKeyboardButton(
                    text="📝 Заметки", callback_data=f"ord:notes:{oid}"
                )
            ]
        )
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✅ Завершить", callback_data=f"ord:done:{oid}"
                ),
                InlineKeyboardButton(
                    text="❌ Отменить", callback_data=f"ord:cancel:{oid}"
                ),
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="◀️ К списку", callback_data="ord:list:0")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def staff_order_notify_kb(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Открыть заявку",
                    callback_data=f"ord:view:{order_id}",
                )
            ]
        ]
    )


def staff_order_chat_kb(order: OrderRequest) -> InlineKeyboardMarkup:
    from database.enums import ACTIVE_ORDER_STATUSES

    buttons: list[list[InlineKeyboardButton]] = []
    if order.status in ACTIVE_ORDER_STATUSES:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✉️ Ответить клиенту",
                    callback_data=f"ord:msg:{order.id}",
                )
            ]
        )
    buttons.append(
        [
            InlineKeyboardButton(
                text="◀️ К заявке", callback_data=f"ord:view:{order.id}"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)
