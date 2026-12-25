from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.filters.role import RoleFilter
from bot.handlers.catalog_helpers import show_product_card
from bot.keyboards.common import categories_kb, main_menu
from bot.keyboards.pagination import products_page_kb
from bot.keyboards.common import cancel_kb
from bot.keyboards.shop import (
    cart_kb,
    my_orders_kb,
    order_confirm_kb,
    shop_order_detail_kb,
)
from bot.states import OrderChatForm, OrderSubmit
from bot.utils.formatters import (
    format_cart,
    format_my_orders_list,
    format_order_request,
)
from bot.utils.notifications import (
    notify_staff_new_order,
    notify_staff_order_chat,
)
from bot.utils.order_views import format_order_with_chat, order_chat_allowed
from database.enums import UserRole
from database.repositories import (
    CartRepository,
    CategoryRepository,
    OrderMessageRepository,
    OrderRequestRepository,
    ProductRepository,
)
from database.models import User
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()
router.message.filter(RoleFilter(UserRole.CLIENT))
router.callback_query.filter(RoleFilter(UserRole.CLIENT))
PREFIX = "shop"


async def _require_profile(message: Message, db_user: User) -> bool:
    if db_user.profile_completed:
        return True
    await message.answer(
        "Сначала заполните анкету: нажмите /start",
    )
    return False


@router.message(F.text == "📦 Каталог")
@router.message(F.text == "🛒 Корзина")
async def shop_catalog_from_menu(
    message: Message, session: AsyncSession, db_user: User
):
    if not await _require_profile(message, db_user):
        return
    if message.text == "🛒 Корзина":
        await _show_cart(message, session, db_user)
        return
    cats = await CategoryRepository(session).list_all()
    if not cats:
        await message.answer("Каталог пока пуст.")
        return
    await message.answer(
        "Выберите раздел:", reply_markup=categories_kb(cats, PREFIX)
    )


@router.message(F.text == "📋 Мои заявки")
async def shop_my_orders(
    message: Message, session: AsyncSession, db_user: User
):
    if not await _require_profile(message, db_user):
        return
    orders = await OrderRequestRepository(session).list_for_user(db_user.id)
    await message.answer(
        format_my_orders_list(orders),
        parse_mode="HTML",
        reply_markup=my_orders_kb(orders),
    )


async def _show_cart(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    items = await CartRepository(session).list_items(db_user.id)
    await message.answer(
        format_cart(items),
        parse_mode="HTML",
        reply_markup=cart_kb(items),
    )


async def _show_category_products(
    callback: CallbackQuery, session: AsyncSession, cat_id: int, page: int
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
    markup = products_page_kb(products, PREFIX, cat_id, page, show_stock=False)
    if callback.message.photo:
        await callback.message.delete()
        await callback.bot.send_message(
            callback.message.chat.id,
            text,
            parse_mode="HTML",
            reply_markup=markup,
        )
    else:
        await callback.message.edit_text(
            text, parse_mode="HTML", reply_markup=markup
        )


@router.callback_query(F.data.startswith(f"{PREFIX}:cat:"))
async def shop_category(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    if not db_user.profile_completed:
        await callback.answer("Заполните анкету: /start", show_alert=True)
        return
    cat_id = int(callback.data.split(":")[-1])
    await _show_category_products(callback, session, cat_id, 0)
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:cpage:"))
async def shop_category_page(callback: CallbackQuery, session: AsyncSession):
    parts = callback.data.split(":")
    await _show_category_products(
        callback, session, int(parts[-2]), int(parts[-1])
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:pidx:"))
async def shop_product(callback: CallbackQuery, session: AsyncSession):
    parts = callback.data.split(":")
    cat_id, idx = int(parts[-2]), int(parts[-1])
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
        shopper=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:pnav:"))
async def shop_product_nav(callback: CallbackQuery, session: AsyncSession):
    parts = callback.data.split(":")
    cat_id, idx = int(parts[-2]), int(parts[-1])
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
        shopper=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:add:"))
async def shop_add_to_cart(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    product_id = int(callback.data.split(":")[-1])
    await CartRepository(session).add(db_user.id, product_id)
    count = await CartRepository(session).count_items(db_user.id)
    await callback.answer(
        f"Добавлено в корзину ({count} шт.)", show_alert=False
    )


async def _edit_cart_ui(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    items = await CartRepository(session).list_items(db_user.id)
    text = format_cart(items)
    markup = cart_kb(items)
    if callback.message.photo:
        await callback.message.delete()
        await callback.bot.send_message(
            callback.message.chat.id,
            text,
            parse_mode="HTML",
            reply_markup=markup,
        )
    else:
        await callback.message.edit_text(
            text, parse_mode="HTML", reply_markup=markup
        )


@router.callback_query(F.data == f"{PREFIX}:cart")
async def shop_cart_callback(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    await _edit_cart_ui(callback, session, db_user)
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:inc:"))
async def shop_cart_inc(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    pid = int(callback.data.split(":")[-1])
    items = await CartRepository(session).list_items(db_user.id)
    item = next((i for i in items if i.product_id == pid), None)
    if item:
        await CartRepository(session).set_quantity(
            db_user.id, pid, item.quantity + 1
        )
    await _edit_cart_ui(callback, session, db_user)
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:dec:"))
async def shop_cart_dec(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    pid = int(callback.data.split(":")[-1])
    items = await CartRepository(session).list_items(db_user.id)
    item = next((i for i in items if i.product_id == pid), None)
    if item:
        await CartRepository(session).set_quantity(
            db_user.id, pid, item.quantity - 1
        )
    await _edit_cart_ui(callback, session, db_user)
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:rm:"))
async def shop_cart_remove(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    pid = int(callback.data.split(":")[-1])
    await CartRepository(session).set_quantity(db_user.id, pid, 0)
    await _edit_cart_ui(callback, session, db_user)
    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:submit")
async def shop_submit_start(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
):
    items = await CartRepository(session).list_items(db_user.id)
    if not items:
        await callback.answer("Корзина пуста", show_alert=True)
        return
    await state.set_state(OrderSubmit.comment)
    await callback.message.answer(
        "Комментарий к заявке (вопросы, сроки, пожелания) "
        "или «-» без комментария:",
        reply_markup=main_menu(UserRole.CLIENT),
    )
    await callback.answer()


@router.message(OrderSubmit.comment)
async def shop_submit_comment(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer(
            "Оформление отменено.", reply_markup=main_menu(UserRole.CLIENT)
        )
        return
    comment = None if message.text.strip() == "-" else message.text.strip()
    await state.update_data(order_comment=comment)
    items = await CartRepository(session).list_items(db_user.id)
    await state.update_data(pending_submit=True)
    await message.answer(
        format_cart(items) + "\n\n<b>Отправить заявку менеджеру?</b>",
        parse_mode="HTML",
        reply_markup=order_confirm_kb(),
    )


@router.callback_query(F.data == "shop:confirm_yes")
async def shop_submit_confirm(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
    bot: Bot,
):
    data = await state.get_data()
    if not data.get("pending_submit"):
        await callback.answer()
        return
    items = await CartRepository(session).list_items(db_user.id)
    if not items:
        await callback.answer("Корзина пуста", show_alert=True)
        await state.clear()
        return
    order = await OrderRequestRepository(session).create_from_cart(
        db_user.id, items, client_comment=data.get("order_comment")
    )
    await CartRepository(session).clear(db_user.id)
    await state.clear()
    await notify_staff_new_order(bot, session, order.id)
    await callback.message.edit_text(
        f"✅ <b>Заявка №{order.id} отправлена!</b>\n\n"
        "Менеджер свяжется с вами в этом чате для консультации.\n\n"
        + format_order_request(order, for_staff=False),
        parse_mode="HTML",
    )
    await callback.message.answer(
        "Главное меню:", reply_markup=main_menu(UserRole.CLIENT)
    )
    await callback.answer()


@router.callback_query(F.data == "shop:confirm_no")
async def shop_submit_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Оформление заявки отменено.")
    await callback.message.answer(
        "Главное меню:", reply_markup=main_menu(UserRole.CLIENT)
    )
    await callback.answer()


@router.callback_query(F.data == "shop:my_orders")
async def shop_my_orders_callback(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    orders = await OrderRequestRepository(session).list_for_user(db_user.id)
    await callback.message.edit_text(
        format_my_orders_list(orders),
        parse_mode="HTML",
        reply_markup=my_orders_kb(orders),
    )
    await callback.answer()


async def open_client_order(
    message: Message,
    session: AsyncSession,
    db_user: User,
    order_id: int,
) -> bool:
    order = await OrderRequestRepository(session).get(order_id)
    if not order or order.user_id != db_user.id:
        await message.answer(
            "Заявка не найдена или недоступна.",
            reply_markup=main_menu(UserRole.CLIENT),
        )
        return False
    await message.answer(
        format_order_with_chat(order, for_staff=False),
        parse_mode="HTML",
        reply_markup=shop_order_detail_kb(order),
    )
    return True


@router.callback_query(F.data.startswith(f"{PREFIX}:order:"))
async def shop_order_detail(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).get(order_id)
    if not order or order.user_id != db_user.id:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        format_order_with_chat(order, for_staff=False),
        parse_mode="HTML",
        reply_markup=shop_order_detail_kb(order),
    )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{PREFIX}:chat:"))
async def shop_chat_start(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
):
    order_id = int(callback.data.split(":")[-1])
    order = await OrderRequestRepository(session).get(order_id)
    if not order or order.user_id != db_user.id:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    if not order_chat_allowed(order):
        await callback.answer("Заявка закрыта для переписки", show_alert=True)
        return
    await state.set_state(OrderChatForm.message)
    await state.update_data(chat_order_id=order_id)
    await callback.message.answer(
        f"Напишите сообщение по заявке №{order_id}:",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(OrderChatForm.message, F.text != "❌ Отмена")
async def shop_chat_send(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
):
    data = await state.get_data()
    order_id = data.get("chat_order_id")
    order = await OrderRequestRepository(session).get(order_id)
    if (
        not order
        or order.user_id != db_user.id
        or not order_chat_allowed(order)
    ):
        await state.clear()
        await message.answer("Заявка не найдена или закрыта.")
        return
    await OrderMessageRepository(session).add(
        order_id, db_user.id, message.text
    )
    client_name = order.user.shopper_name or order.user.full_name or "Клиент"
    await notify_staff_order_chat(
        bot,
        session,
        order_id,
        preview=f"{client_name}: {message.text}",
    )
    await message.answer(
        "✅ Сообщение отправлено. Менеджер ответит в переписке по этой заявке.",
        reply_markup=main_menu(UserRole.CLIENT),
    )
    await state.clear()


@router.message(OrderChatForm.message, F.text == "❌ Отмена")
async def shop_chat_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu(UserRole.CLIENT))


@router.callback_query(F.data == f"{PREFIX}:back_cats")
async def shop_back_cats(callback: CallbackQuery, session: AsyncSession):
    cats = await CategoryRepository(session).list_all()
    text = "Выберите раздел:"
    markup = categories_kb(cats, PREFIX)
    if callback.message.photo:
        await callback.message.delete()
        await callback.bot.send_message(
            callback.message.chat.id, text, reply_markup=markup
        )
    else:
        await callback.message.edit_text(text, reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:catalog")
async def shop_to_catalog(
    callback: CallbackQuery, session: AsyncSession, db_user: User
):
    if not db_user.profile_completed:
        await callback.answer("Заполните анкету: /start", show_alert=True)
        return
    cats = await CategoryRepository(session).list_all()
    await callback.message.answer(
        "Выберите раздел:", reply_markup=categories_kb(cats, PREFIX)
    )
    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:menu")
async def shop_menu(callback: CallbackQuery, db_user: User):
    await callback.message.answer(
        "Главное меню:", reply_markup=main_menu(db_user.role)
    )
    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:noop")
async def shop_noop(callback: CallbackQuery):
    await callback.answer()
