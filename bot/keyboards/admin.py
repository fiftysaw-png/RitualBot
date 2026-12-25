from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

ADMIN_PANEL_TEXT = (
    "<b>⚙️ Админ-панель</b>\n\nКаталог, продавцы и отчёты. Выберите действие:"
)

PREFIX = "adm"


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ Категория", callback_data=f"{PREFIX}:cat"
                ),
                InlineKeyboardButton(
                    text="➕ Товар", callback_data=f"{PREFIX}:prod"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="👥 Продавцы", callback_data=f"{PREFIX}:sellers"
                ),
                InlineKeyboardButton(
                    text="➕ Продавец", callback_data=f"{PREFIX}:seller_add"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📊 Статистика", callback_data=f"{PREFIX}:stats"
                ),
                InlineKeyboardButton(
                    text="📋 Заявки", callback_data=f"{PREFIX}:orders"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📥 Excel-отчёт", callback_data=f"{PREFIX}:export"
                ),
            ],
        ]
    )


def admin_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="◀️ В админ-панель", callback_data=f"{PREFIX}:panel"
                )
            ]
        ]
    )
