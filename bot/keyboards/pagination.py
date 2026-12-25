from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import Product

CATALOG_PAGE_SIZE = 5


def _footer_row(prefix: str) -> list[InlineKeyboardButton]:
    if prefix == "shop":
        return [
            InlineKeyboardButton(
                text="🏠 Меню", callback_data=f"{prefix}:menu"
            )
        ]
    return [
        InlineKeyboardButton(
            text="❌ Отмена", callback_data=f"{prefix}:cancel"
        )
    ]


def _total_pages(count: int, page_size: int = CATALOG_PAGE_SIZE) -> int:
    return max(1, (count + page_size - 1) // page_size)


def products_page_kb(
    products: list[Product],
    prefix: str,
    cat_id: int,
    page: int,
    *,
    show_stock: bool = True,
) -> InlineKeyboardMarkup:
    total = len(products)
    pages = _total_pages(total)
    page = max(0, min(page, pages - 1))
    start = page * CATALOG_PAGE_SIZE
    chunk = products[start:start + CATALOG_PAGE_SIZE]

    buttons: list[list[InlineKeyboardButton]] = []
    for i, p in enumerate(chunk):
        idx = start + i
        if show_stock:
            label = f"{p.name} — {p.price} ₽ (склад: {p.stock_quantity})"
        else:
            label = f"{p.name} — {p.price} ₽"
        if len(label) > 64:
            label = label[:61] + "…"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"{prefix}:pidx:{cat_id}:{idx}",
                )
            ]
        )

    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=f"{prefix}:cpage:{cat_id}:{page - 1}",
            )
        )
    nav.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{pages}",
            callback_data=f"{prefix}:noop",
        )
    )
    if page < pages - 1:
        nav.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=f"{prefix}:cpage:{cat_id}:{page + 1}",
            )
        )
    if nav:
        buttons.append(nav)

    buttons.append(
        [
            InlineKeyboardButton(
                text="◀️ Категории", callback_data=f"{prefix}:back_cats"
            )
        ]
    )
    buttons.append(_footer_row(prefix))
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def product_detail_kb(
    prefix: str,
    cat_id: int,
    idx: int,
    total: int,
) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    nav: list[InlineKeyboardButton] = []
    if idx > 0:
        nav.append(
            InlineKeyboardButton(
                text="◀️ Пред.",
                callback_data=f"{prefix}:pnav:{cat_id}:{idx - 1}",
            )
        )
    nav.append(
        InlineKeyboardButton(
            text=f"{idx + 1}/{total}",
            callback_data=f"{prefix}:noop",
        )
    )
    if idx < total - 1:
        nav.append(
            InlineKeyboardButton(
                text="След. ▶️",
                callback_data=f"{prefix}:pnav:{cat_id}:{idx + 1}",
            )
        )
    if nav:
        buttons.append(nav)

    buttons.append(
        [
            InlineKeyboardButton(
                text="◀️ К списку", callback_data=f"{prefix}:cpage:{cat_id}:0"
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
    buttons.append(_footer_row(prefix))
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def shop_product_detail_kb(
    prefix: str,
    cat_id: int,
    idx: int,
    total: int,
    product_id: int,
) -> InlineKeyboardMarkup:
    rows = product_detail_kb(prefix, cat_id, idx, total).inline_keyboard.copy()
    rows.insert(
        -2,
        [
            InlineKeyboardButton(
                text="🛒 В корзину",
                callback_data=f"{prefix}:add:{product_id}",
            ),
            InlineKeyboardButton(
                text="🛒 Корзина", callback_data=f"{prefix}:cart"
            ),
        ],
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def clients_list_kb(
    page: int, total_pages: int, *, searching: bool = False
) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="◀️", callback_data=f"clt:page:{page - 1}"
            )
        )
    nav.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{total_pages}", callback_data="clt:noop"
        )
    )
    if page < total_pages - 1:
        nav.append(
            InlineKeyboardButton(
                text="▶️", callback_data=f"clt:page:{page + 1}"
            )
        )
    if nav:
        buttons.append(nav)

    if searching:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✖️ Сбросить поиск", callback_data="clt:clear_search"
                )
            ]
        )
    else:
        buttons.append(
            [InlineKeyboardButton(text="🔍 Поиск", callback_data="clt:search")]
        )

    buttons.append(
        [InlineKeyboardButton(text="➕ Новый клиент", callback_data="clt:add")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)
