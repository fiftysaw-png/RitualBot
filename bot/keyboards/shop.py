from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.utils.time import format_datetime
from database.models import CartItem, OrderRequest


def cart_kb(items: list[CartItem]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    for item in items:
        pid = item.product_id
        name = item.product.name
        if len(name) > 18:
            name = name[:15] + "…"
        buttons.append(
            [
                InlineKeyboardButton(
                    text="➖", callback_data=f"shop:dec:{pid}"
                ),
                InlineKeyboardButton(text=name, callback_data="shop:noop"),
                InlineKeyboardButton(
                    text="➕", callback_data=f"shop:inc:{pid}"
                ),
            ]
        )
        buttons.append(
            [
                InlineKeyboardButton(
                    text="🗑 Убрать", callback_data=f"shop:rm:{pid}"
                )
            ]
        )
    buttons.append(
        [
            InlineKeyboardButton(
                text="✅ Оформить заявку", callback_data="shop:submit"
            )
        ]
    )
    buttons.append(
        [
            InlineKeyboardButton(
                text="📦 Каталог", callback_data="shop:catalog"
            ),
            InlineKeyboardButton(text="🏠 Меню", callback_data="shop:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def my_orders_kb(orders: list[OrderRequest]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    for o in orders[:8]:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=(
                        f"№{o.id} — "
                        f"{format_datetime(o.created_at, '%d.%m.%Y')}"
                    ),
                    callback_data=f"shop:order:{o.id}",
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="🏠 Меню", callback_data="shop:menu")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def shop_order_reply_kb(order_id: int) -> InlineKeyboardMarkup:
    """Кнопки под уведомлением от менеджера — быстрый ответ."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💬 Ответить",
                    callback_data=f"shop:chat:{order_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📋 Открыть заявку",
                    callback_data=f"shop:order:{order_id}",
                )
            ],
        ]
    )


def shop_order_detail_kb(order: OrderRequest) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    from database.enums import ACTIVE_ORDER_STATUSES

    if order.status in ACTIVE_ORDER_STATUSES:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="💬 Написать по заявке",
                    callback_data=f"shop:chat:{order.id}",
                )
            ]
        )
    buttons.append(
        [
            InlineKeyboardButton(
                text="◀️ К списку", callback_data="shop:my_orders"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def order_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Отправить", callback_data="shop:confirm_yes"
                ),
                InlineKeyboardButton(
                    text="❌ Отмена", callback_data="shop:confirm_no"
                ),
            ]
        ]
    )
