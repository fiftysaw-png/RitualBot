from datetime import date, datetime

from decimal import Decimal, InvalidOperation


from aiogram import F, Router

from aiogram.fsm.context import FSMContext

from aiogram.types import CallbackQuery, Message


from bot.filters.role import RoleFilter

from bot.keyboards.common import cancel_kb, categories_kb, main_menu

from bot.keyboards.pagination import products_page_kb

from bot.states import SaleForm

from bot.utils.phone import (
    PHONE_INVALID,
    PHONE_PROMPT,
    format_ru_phone,
    parse_ru_phone,
)
from bot.utils.time import tomsk_today

from database.enums import UserRole

from database.repositories import (
    CategoryRepository,
    ClientRepository,
    ProductRepository,
    SaleRepository,
)

from database.models import User

from sqlalchemy.ext.asyncio import AsyncSession


router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))

PREFIX = "sale"


@router.message(F.text == "🛒 Продажа")
async def sale_start(
    message: Message, state: FSMContext, session: AsyncSession
):

    cats = await CategoryRepository(session).list_all()

    if not cats:
        await message.answer("Каталог пуст — нельзя оформить продажу.")

        return

    await state.set_state(SaleForm.category)

    await message.answer(
        "Выберите раздел:", reply_markup=categories_kb(cats, PREFIX)
    )


async def _show_sale_products(
    callback: CallbackQuery,
    session: AsyncSession,
    cat_id: int,
    page: int,
) -> None:

    products = await ProductRepository(session).list_by_category(cat_id)

    in_stock = [p for p in products if p.stock_quantity > 0]

    if not in_stock:
        await callback.answer("Нет товаров в наличии", show_alert=True)

        return

    cat = await CategoryRepository(session).get(cat_id)

    title = cat.name if cat else "Раздел"

    total_pages = max(1, (len(in_stock) + 4) // 5)

    page = max(0, min(page, total_pages - 1))

    text = f"<b>{title}</b>\nВыберите товар (стр. {page + 1}/{total_pages}):"

    markup = products_page_kb(in_stock, PREFIX, cat_id, page, show_stock=True)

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


@router.callback_query(SaleForm.category, F.data.startswith(f"{PREFIX}:cat:"))
async def sale_category(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):

    cat_id = int(callback.data.split(":")[-1])

    await state.update_data(category_id=cat_id)

    await state.set_state(SaleForm.product)

    await _show_sale_products(callback, session, cat_id, 0)

    await callback.answer()


@router.callback_query(SaleForm.product, F.data.startswith(f"{PREFIX}:cpage:"))
async def sale_category_page(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):

    parts = callback.data.split(":")

    cat_id = int(parts[-2])

    page = int(parts[-1])

    await _show_sale_products(callback, session, cat_id, page)

    await callback.answer()


@router.callback_query(SaleForm.product, F.data.startswith(f"{PREFIX}:pidx:"))
async def sale_product(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):

    parts = callback.data.split(":")

    cat_id = int(parts[-2])

    idx = int(parts[-1])

    products = await ProductRepository(session).list_by_category(cat_id)

    in_stock = [p for p in products if p.stock_quantity > 0]

    if idx < 0 or idx >= len(in_stock):
        await callback.answer("Товар недоступен", show_alert=True)

        return

    product = in_stock[idx]

    if product.stock_quantity < 1:
        await callback.answer("Товар недоступен", show_alert=True)

        return

    await state.update_data(
        product_id=product.id, default_amount=str(product.price)
    )

    await state.set_state(SaleForm.client_search)

    await callback.message.edit_text(
        f"Товар: <b>{product.name}</b> — {product.price} ₽\n\n"
        "Введите имя или телефон клиента для поиска\n"
        "или «+» для нового клиента:",
        parse_mode="HTML",
    )

    await callback.answer()


@router.callback_query(SaleForm.category, F.data == f"{PREFIX}:back_cats")
async def sale_back_categories(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):

    cats = await CategoryRepository(session).list_all()

    await state.set_state(SaleForm.category)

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


@router.callback_query(SaleForm.product, F.data == f"{PREFIX}:back_cats")
async def sale_back_categories_from_products(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
):

    await sale_back_categories(callback, state, session)


@router.callback_query(F.data == f"{PREFIX}:noop")
async def sale_noop(callback: CallbackQuery):

    await callback.answer()


@router.message(SaleForm.client_search)
async def sale_client_search(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):

    if message.text == "❌ Отмена":
        await state.clear()

        await message.answer("Отменено.", reply_markup=main_menu(db_user.role))

        return

    if message.text.strip() == "+":
        await state.set_state(SaleForm.client_new_name)

        await message.answer("ФИО клиента:", reply_markup=cancel_kb())

        return

    query = message.text.strip()

    clients = await ClientRepository(session).search(query)

    if not clients:
        await message.answer(
            "Не найдено. Попробуйте снова или «+» для нового."
        )

        return

    exact = [c for c in clients if c.full_name.lower() == query.lower()]

    if len(exact) == 1:
        await state.update_data(client_id=exact[0].id)

        await _ask_amount(message, state)

        return

    if len(clients) == 1:
        await state.update_data(client_id=clients[0].id)

        await _ask_amount(message, state)

        return

    lines = ["Найдено несколько, введите точное ФИО:"]

    for c in clients[:10]:
        phone = (
            format_ru_phone(c.phone)
            if c.phone and len(c.phone) == 10
            else (c.phone or "без тел.")
        )

        lines.append(f"• {c.full_name} — {phone}")

    await message.answer("\n".join(lines))


@router.callback_query(F.data == f"{PREFIX}:cancel")
async def sale_cancel(
    callback: CallbackQuery, state: FSMContext, db_user: User
):

    await state.clear()

    await callback.message.edit_text("Продажа отменена.")

    await callback.message.answer(
        "Меню:", reply_markup=main_menu(db_user.role)
    )

    await callback.answer()


@router.message(SaleForm.client_new_name, F.text != "❌ Отмена")
async def sale_new_name(message: Message, state: FSMContext):

    await state.update_data(new_client_name=message.text.strip())

    await state.set_state(SaleForm.client_new_phone)

    await message.answer(PHONE_PROMPT, reply_markup=cancel_kb())


@router.message(SaleForm.client_new_phone, F.text != "❌ Отмена")
async def sale_new_phone(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
):

    phone = parse_ru_phone(message.text)

    if not phone:
        await message.answer(PHONE_INVALID, reply_markup=cancel_kb())

        return

    await state.update_data(new_client_phone=phone)

    data = await state.get_data()

    client = await ClientRepository(session).create(
        full_name=data["new_client_name"],
        phone=data["new_client_phone"],
        address=None,
        created_by_id=db_user.id,
    )

    await state.update_data(client_id=client.id)

    await _ask_amount(message, state)


async def _ask_amount(message: Message, state: FSMContext):

    data = await state.get_data()

    await state.set_state(SaleForm.amount)

    await message.answer(
        f"Сумма продажи (по умолчанию {data.get('default_amount')} ₽):",
        reply_markup=cancel_kb(),
    )


@router.message(SaleForm.amount, F.text != "❌ Отмена")
async def sale_amount(message: Message, state: FSMContext):

    text = message.text.strip()

    data = await state.get_data()

    if text == "-":
        amount = Decimal(data["default_amount"])

    else:
        try:
            amount = Decimal(text.replace(",", ".").replace(" ", ""))

        except InvalidOperation:
            await message.answer("Введите число или «-» для цены по каталогу.")

            return

    await state.update_data(amount=str(amount))

    await state.set_state(SaleForm.sale_date)

    await message.answer(
        "Дата продажи (ДД.ММ.ГГГГ) или «-» для сегодня:",
        reply_markup=cancel_kb(),
    )


@router.message(SaleForm.sale_date, F.text != "❌ Отмена")
async def sale_date(message: Message, state: FSMContext):

    if message.text.strip() == "-":
        sale_d = tomsk_today()

    else:
        try:
            sale_d = datetime.strptime(message.text.strip(), "%d.%m.%Y").date()

        except ValueError:
            await message.answer("Формат: ДД.ММ.ГГГГ")

            return

    await state.update_data(sale_date=sale_d.isoformat())

    await state.set_state(SaleForm.installation_date)

    await message.answer(
        "Дата установки (ДД.ММ.ГГГГ) или «-» пропустить:",
        reply_markup=cancel_kb(),
    )


@router.message(SaleForm.installation_date, F.text != "❌ Отмена")
async def sale_install_date(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):

    if message.text.strip() == "-":
        await state.update_data(installation_date=None, installation_time=None)

        await _finish_sale(message, state, session, db_user)

        return

    try:
        inst_d = datetime.strptime(message.text.strip(), "%d.%m.%Y").date()

    except ValueError:
        await message.answer("Формат: ДД.ММ.ГГГГ")

        return

    await state.update_data(installation_date=inst_d.isoformat())

    await state.set_state(SaleForm.installation_time)

    await message.answer(
        "Время установки (например 10:00) или «-»:", reply_markup=cancel_kb()
    )


@router.message(SaleForm.installation_time)
async def sale_install_time(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):

    if message.text == "❌ Отмена":
        await state.clear()

        await message.answer("Отменено.", reply_markup=main_menu(db_user.role))

        return

    inst_time = None if message.text.strip() == "-" else message.text.strip()

    await state.update_data(installation_time=inst_time)

    await _finish_sale(message, state, session, db_user)


async def _finish_sale(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
):

    data = await state.get_data()

    inst_date = None

    if data.get("installation_date"):
        inst_date = date.fromisoformat(data["installation_date"])

    sale = await SaleRepository(session).create_sale(
        product_id=data["product_id"],
        client_id=data["client_id"],
        seller_id=db_user.id,
        amount=Decimal(data["amount"]),
        sale_date=date.fromisoformat(data["sale_date"]),
        installation_date=inst_date,
        installation_time=data.get("installation_time"),
    )

    await state.clear()

    if not sale:
        await message.answer(
            "Ошибка: товар закончился на складе.",
            reply_markup=main_menu(db_user.role),
        )

        return

    await message.answer(
        "✅ Продажа зарегистрирована. Остаток на складе уменьшен.",
        reply_markup=main_menu(db_user.role),
    )
