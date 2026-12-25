from aiogram import F, Router

from aiogram.filters import Command

from aiogram.fsm.context import FSMContext

from aiogram.types import Message


from bot.filters.role import RoleFilter

from bot.keyboards.common import cancel_kb, main_menu

from bot.states import SellerForm

from database.enums import UserRole

from database.repositories import UserRepository

from database.models import User

from sqlalchemy.ext.asyncio import AsyncSession


router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN))


async def format_sellers_text(session: AsyncSession) -> str:

    sellers = await UserRepository(session).list_sellers()

    if not sellers:
        return (
            "<b>Продавцы</b>\n\n"
            "Пока нет. Добавьте: ⚙️ Админ-панель → ➕ Продавец\n"
            "(нужен Telegram ID сотрудника — @userinfobot)"
        )

    lines = ["<b>Продавцы:</b>"]

    for s in sellers:
        lines.append(
            f"• {s.full_name or '—'} (@{s.username or '—'}) — "
            f"ID: <code>{s.telegram_id}</code>"
        )

    return "\n".join(lines)


async def start_add_seller(message: Message, state: FSMContext) -> None:

    await state.set_state(SellerForm.telegram_id)

    await message.answer(
        "Введите Telegram ID нового продавца (число):",
        reply_markup=cancel_kb(),
    )


@router.message(Command("sellers"))
async def cmd_sellers(message: Message, session: AsyncSession):

    await message.answer(
        await format_sellers_text(session),
        parse_mode="HTML",
    )


@router.message(Command("add_seller"))
async def cmd_add_seller(message: Message, state: FSMContext):

    await start_add_seller(message, state)


@router.message(SellerForm.telegram_id, F.text != "❌ Отмена")
async def add_seller_id(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):

    if not message.text.strip().isdigit():
        await message.answer("ID должен быть числом.")

        return

    tg_id = int(message.text.strip())

    user = await UserRepository(session).set_role(tg_id, UserRole.SELLER)

    await state.clear()

    if user:
        await message.answer(
            f"Продавец назначен: "
            f"{user.full_name or user.username or tg_id}\n\n"
            "Продолжить: ⚙️ Админ-панель",
            reply_markup=main_menu(db_user.role),
        )

    else:
        await message.answer(
            f"Пользователь {tg_id} ещё не писал боту. "
            "Попросите его нажать /start, "
            f"затем повторите в ⚙️ Админ-панель → ➕ Продавец.",
            reply_markup=main_menu(db_user.role),
        )


@router.message(SellerForm.telegram_id, F.text == "❌ Отмена")
async def cancel_seller(message: Message, state: FSMContext, db_user: User):

    await state.clear()

    await message.answer("Отменено.", reply_markup=main_menu(db_user.role))
