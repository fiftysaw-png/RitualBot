from aiogram import F, Router

from aiogram.types import CallbackQuery, Message


from bot.filters.role import RoleFilter
from bot.handlers.catalog_helpers import show_product_card

from bot.keyboards.common import categories_kb, main_menu

from bot.keyboards.pagination import products_page_kb

from database.enums import UserRole

from database.repositories import CategoryRepository, ProductRepository

from database.models import User

from sqlalchemy.ext.asyncio import AsyncSession


router = Router()
router.message.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))
router.callback_query.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))

PREFIX = "view"


@router.message(F.text == "📦 Каталог")
async def catalog_menu(message: Message, session: AsyncSession, db_user: User):

    cats = await CategoryRepository(session).list_all()

    if not cats:
        if db_user.role == UserRole.ADMIN:
            await message.answer(
                "Каталог пуст. Добавьте раздел: ⚙️ Админ-панель → ➕ Категория."
            )

        else:
            await message.answer("Каталог пока пуст.")

        return

    await message.answer(
        "Выберите раздел:",
        reply_markup=categories_kb(cats, PREFIX),
    )


async def _show_category_products(
    callback: CallbackQuery,
    session: AsyncSession,
    cat_id: int,
    page: int,
) -> None:

    products = await ProductRepository(session).list_by_category(cat_id)

    if not products:
        await callback.answer("В этом разделе нет товаров", show_alert=True)

        return

    cat = await CategoryRepository(session).get(cat_id)

    title = cat.name if cat else "Раздел"

    total_pages = max(1, (len(products) + 4) // 5)

    page = max(0, min(page, total_pages - 1))

    text = f"<b>{title}</b>\nВыберите товар (стр. {page + 1}/{total_pages}):"

    markup = products_page_kb(products, PREFIX, cat_id, page, show_stock=True)

    if callback.message.photo:
        await callback.message.delete()

        await callback.bot.send_message(
            chat_id=callback.message.chat.id,
            text=text,
            parse_mode="HTML",
            reply_markup=markup,
        )

    else:
        await callback.message.edit_text(
            text, parse_mode="HTML", reply_markup=markup
        )


@router.callback_query(F.data.startswith(f"{PREFIX}:cat:"))
async def catalog_category(callback: CallbackQuery, session: AsyncSession):

    cat_id = int(callback.data.split(":")[-1])

    await _show_category_products(callback, session, cat_id, 0)

    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:cpage:"))
async def catalog_category_page(
    callback: CallbackQuery, session: AsyncSession
):

    parts = callback.data.split(":")

    cat_id = int(parts[-2])

    page = int(parts[-1])

    await _show_category_products(callback, session, cat_id, page)

    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:pidx:"))
async def catalog_product_by_index(
    callback: CallbackQuery, session: AsyncSession
):

    parts = callback.data.split(":")

    cat_id = int(parts[-2])

    idx = int(parts[-1])

    products = await ProductRepository(session).list_by_category(cat_id)

    if idx < 0 or idx >= len(products):
        await callback.answer("Товар не найден", show_alert=True)

        return

    product = await ProductRepository(session).get_with_category(
        products[idx].id
    )

    if not product:
        await callback.answer("Товар не найден", show_alert=True)

        return

    await show_product_card(
        callback,
        product,
        prefix=PREFIX,
        cat_id=cat_id,
        idx=idx,
        total=len(products),
    )

    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:pnav:"))
async def catalog_product_nav(callback: CallbackQuery, session: AsyncSession):

    parts = callback.data.split(":")

    cat_id = int(parts[-2])

    idx = int(parts[-1])

    products = await ProductRepository(session).list_by_category(cat_id)

    if idx < 0 or idx >= len(products):
        await callback.answer()

        return

    product = await ProductRepository(session).get_with_category(
        products[idx].id
    )

    if not product:
        await callback.answer("Товар не найден", show_alert=True)

        return

    await show_product_card(
        callback,
        product,
        prefix=PREFIX,
        cat_id=cat_id,
        idx=idx,
        total=len(products),
    )

    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:noop")
async def catalog_noop(callback: CallbackQuery):

    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:back_cats")
async def catalog_back(callback: CallbackQuery, session: AsyncSession):

    cats = await CategoryRepository(session).list_all()

    if callback.message.photo:
        await callback.message.delete()

        await callback.bot.send_message(
            chat_id=callback.message.chat.id,
            text="Выберите раздел:",
            reply_markup=categories_kb(cats, PREFIX),
        )

    else:
        await callback.message.edit_text(
            "Выберите раздел:",
            reply_markup=categories_kb(cats, PREFIX),
        )

    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:cancel")
async def catalog_cancel(callback: CallbackQuery, db_user: User):

    await callback.message.delete()

    await callback.message.answer(
        "Отменено.", reply_markup=main_menu(db_user.role)
    )

    await callback.answer()
