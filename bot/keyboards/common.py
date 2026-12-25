from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.keyboards.pagination import _footer_row
from database.enums import UserRole


def main_menu(role: UserRole) -> ReplyKeyboardMarkup:
    if role == UserRole.ADMIN:
        rows = [
            ["📦 Каталог", "🛒 Продажа"],
            ["📅 Установки", "👤 Клиенты"],
            ["📋 Заявки", "⚙️ Админ-панель"],
        ]
    elif role == UserRole.SELLER:
        rows = [
            ["📦 Каталог", "🛒 Продажа"],
            ["📅 Установки", "👤 Клиенты"],
            ["📋 Заявки"],
        ]
    else:
        rows = [
            ["📦 Каталог", "🛒 Корзина"],
            ["📋 Мои заявки"],
        ]
    keyboard = [[KeyboardButton(text=t) for t in row] for row in rows]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
    )


def back_inline(callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад", callback_data=callback)]
        ]
    )


def categories_kb(categories: list, prefix: str) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text=c.name, callback_data=f"{prefix}:cat:{c.id}"
            )
        ]
        for c in categories
    ]
    buttons.append(_footer_row(prefix))
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def products_kb(products: list, prefix: str) -> InlineKeyboardMarkup:
    buttons = []
    for p in products:
        label = f"{p.name} — {p.price} ₽ (склад: {p.stock_quantity})"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=label, callback_data=f"{prefix}:prod:{p.id}"
                )
            ]
        )
    buttons.append(
        [
            InlineKeyboardButton(
                text="◀️ Категории", callback_data=f"{prefix}:back_cats"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_kb(yes_cb: str, no_cb: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да", callback_data=yes_cb),
                InlineKeyboardButton(text="❌ Нет", callback_data=no_cb),
            ]
        ]
    )
