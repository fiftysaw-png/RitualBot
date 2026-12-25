from aiogram import F, Router

from aiogram.fsm.context import FSMContext

from aiogram.types import CallbackQuery, Message


from bot.filters.role import RoleFilter

from bot.keyboards.common import cancel_kb, main_menu

from bot.keyboards.pagination import clients_list_kb

from bot.states import ClientForm, ClientList

from bot.utils.formatters import format_clients_list

from database.enums import UserRole

from database.repositories import ClientRepository, SaleRepository

from database.models import User

from bot.utils.phone import PHONE_INVALID, PHONE_PROMPT, parse_ru_phone

from sqlalchemy.ext.asyncio import AsyncSession


router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN, UserRole.SELLER))


CLIENTS_PAGE_SIZE = 8

PREFIX = "clt"


async def _render_clients_page(
    session: AsyncSession,
    page: int,
    search: str | None = None,
) -> tuple[str, int]:

    repo = SaleRepository(session)

    total = await repo.count_orders(search)

    total_pages = max(1, (total + CLIENTS_PAGE_SIZE - 1) // CLIENTS_PAGE_SIZE)

    page = max(0, min(page, total_pages - 1))

    sales = await repo.list_orders(
        offset=page * CLIENTS_PAGE_SIZE, limit=CLIENTS_PAGE_SIZE, search=search
    )

    text = format_clients_list(
        sales, page=page, total_pages=total_pages, search=search
    )

    return text, total_pages


@router.message(F.text == "👤 Клиенты")
async def clients_menu(
    message: Message, session: AsyncSession, state: FSMContext
):

    await state.clear()

    text, total_pages = await _render_clients_page(session, 0)

    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=clients_list_kb(0, total_pages),
    )


@router.callback_query(F.data.startswith(f"{PREFIX}:page:"))
async def clients_page(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
):

    page = int(callback.data.split(":")[-1])

    data = await state.get_data()

    search = data.get("clients_search")

    text, total_pages = await _render_clients_page(session, page, search)

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=clients_list_kb(
            page, total_pages, searching=bool(search)
        ),
    )

    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:search")
async def clients_search_start(callback: CallbackQuery, state: FSMContext):

    await state.set_state(ClientList.search)

    await callback.message.edit_text(
        "🔍 <b>Поиск клиента</b>\nВведите ФИО или телефон:",
        parse_mode="HTML",
        reply_markup=clients_list_kb(0, 1, searching=True),
    )

    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:clear_search")
async def clients_clear_search(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
):

    await state.update_data(clients_search=None)

    text, total_pages = await _render_clients_page(session, 0)

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=clients_list_kb(0, total_pages),
    )

    await callback.answer()


@router.message(ClientList.search, F.text == "❌ Отмена")
async def clients_search_cancel(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):
    await state.update_data(clients_search=None)
    await state.set_state()
    text, total_pages = await _render_clients_page(session, 0)
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=clients_list_kb(0, total_pages),
    )


@router.message(ClientList.search, F.text)
async def clients_search_query(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):

    query = message.text.strip()

    await state.update_data(clients_search=query)

    await state.set_state(None)

    text, total_pages = await _render_clients_page(session, 0, query)

    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=clients_list_kb(0, total_pages, searching=True),
    )


@router.callback_query(F.data == f"{PREFIX}:add")
async def clients_add_start(callback: CallbackQuery, state: FSMContext):

    await state.set_state(ClientForm.full_name)

    await callback.message.answer("ФИО клиента:", reply_markup=cancel_kb())

    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:noop")
async def clients_noop(callback: CallbackQuery):

    await callback.answer()


@router.message(F.text.lower() == "+ клиент")
async def add_client_start(message: Message, state: FSMContext):

    await state.set_state(ClientForm.full_name)

    await message.answer("ФИО клиента:", reply_markup=cancel_kb())


@router.message(ClientForm.full_name, F.text != "❌ Отмена")
async def client_name(message: Message, state: FSMContext):

    await state.update_data(full_name=message.text.strip())

    await state.set_state(ClientForm.phone)

    await message.answer(PHONE_PROMPT, reply_markup=cancel_kb())


@router.message(ClientForm.phone, F.text != "❌ Отмена")
async def client_phone(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
):

    phone = parse_ru_phone(message.text)

    if not phone:
        await message.answer(PHONE_INVALID, reply_markup=cancel_kb())

        return

    await state.update_data(phone=phone)

    data = await state.get_data()

    await ClientRepository(session).create(
        full_name=data["full_name"],
        phone=data["phone"],
        address=None,
        created_by_id=db_user.id,
    )

    await state.clear()

    await message.answer(
        "Клиент добавлен.", reply_markup=main_menu(db_user.role)
    )
