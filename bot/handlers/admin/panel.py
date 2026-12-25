from aiogram import Bot, F, Router

from aiogram.filters import Command

from aiogram.fsm.context import FSMContext

from aiogram.types import CallbackQuery, Message



from bot.filters.role import RoleFilter

from bot.handlers.admin.categories import start_add_category

from bot.handlers.admin.products import start_add_product

from bot.handlers.admin.sellers import format_sellers_text, start_add_seller

from bot.handlers.admin.stats import build_stats_text

from bot.keyboards.admin import ADMIN_PANEL_TEXT, admin_back_kb, admin_panel_kb

from database.enums import UserRole

from sqlalchemy.ext.asyncio import AsyncSession



router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN))

router.callback_query.filter(RoleFilter(UserRole.ADMIN))





@router.message(F.text == "⚙️ Админ-панель")

@router.message(Command("admin"))

async def admin_panel(message: Message):

    await message.answer(

        ADMIN_PANEL_TEXT,

        parse_mode="HTML",

        reply_markup=admin_panel_kb(),

    )





@router.callback_query(F.data == "adm:panel")

async def admin_panel_callback(callback: CallbackQuery):

    await callback.message.edit_text(

        ADMIN_PANEL_TEXT,

        parse_mode="HTML",

        reply_markup=admin_panel_kb(),

    )

    await callback.answer()





@router.callback_query(F.data == "adm:cat")

async def admin_add_category(callback: CallbackQuery, state: FSMContext):

    await start_add_category(callback.message, state)

    await callback.answer()





@router.callback_query(F.data == "adm:prod")

async def admin_add_product(callback: CallbackQuery, state: FSMContext, session: AsyncSession):

    started = await start_add_product(callback.message, state, session)

    if started:

        await callback.answer()

    else:

        await callback.answer("Сначала добавьте категорию", show_alert=True)





@router.callback_query(F.data == "adm:sellers")

async def admin_list_sellers(callback: CallbackQuery, session: AsyncSession):

    text = await format_sellers_text(session)

    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_back_kb())

    await callback.answer()





@router.callback_query(F.data == "adm:seller_add")

async def admin_add_seller(callback: CallbackQuery, state: FSMContext):

    await start_add_seller(callback.message, state)

    await callback.answer()





@router.callback_query(F.data == "adm:stats")

async def admin_stats(callback: CallbackQuery, session: AsyncSession):

    text = await build_stats_text(session)

    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_back_kb())

    await callback.answer()





@router.callback_query(F.data == "adm:orders")

async def admin_orders(callback: CallbackQuery, session: AsyncSession):

    from bot.handlers.order_requests import _build_list_page

    from database.repositories import OrderRequestRepository



    pending = await OrderRequestRepository(session).count_pending()

    text, markup, _ = await _build_list_page(session, 0)

    await callback.message.edit_text(

        f"📋 <b>Заявки клиентов</b>\n\nАктивных: {pending}\n\n{text}",

        parse_mode="HTML",

        reply_markup=markup,

    )

    await callback.answer()





@router.callback_query(F.data == "adm:export")

async def admin_export(callback: CallbackQuery, bot: Bot):

    from bot.services.export import build_weekly_report



    await callback.answer("Формирую отчёт…")

    try:

        document = await build_weekly_report()

        await bot.send_document(

            callback.from_user.id,

            document,

            caption="📊 Отчёт за последние 7 дней",

        )

    except Exception as e:

        await callback.message.answer(f"❌ Ошибка отчёта: {e}")


