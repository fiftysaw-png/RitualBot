from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.handlers.shop import open_client_order
from bot.handlers.shop_onboarding import start_shopper_onboarding
from bot.keyboards.common import main_menu
from database.enums import UserRole
from database.models import User
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()


def _parse_order_deep_link(text: str | None) -> int | None:
    if not text:
        return None
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if payload.startswith("order_"):
        try:
            return int(payload.removeprefix("order_"))
        except ValueError:
            return None
    return None


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    db_user: User | None,
    state: FSMContext,
    session: AsyncSession,
):
    if not db_user:
        await message.answer(
            "Ошибка авторизации. Попробуйте ещё раз через /start"
        )
        return

    order_id = _parse_order_deep_link(message.text)

    if db_user.role == UserRole.CLIENT:
        if not db_user.profile_completed:
            await start_shopper_onboarding(message, state)
            return
        if order_id is not None:
            opened = await open_client_order(
                message, session, db_user, order_id
            )
            if opened:
                await message.answer(
                    "Главное меню:",
                    reply_markup=main_menu(UserRole.CLIENT),
                )
                return
        await message.answer(
            f"Здравствуйте, "
            f"{db_user.shopper_name or db_user.full_name or 'гость'}!\n\n"
            "Просматривайте каталог, добавляйте товары в корзину "
            "и отправьте заявку — "
            "менеджер свяжется с вами для консультации. "
            "Установку при необходимости "
            "обсуждают в переписке по заявке.",
            reply_markup=main_menu(UserRole.CLIENT),
        )
        return

    await message.answer(
        f"Здравствуйте, {db_user.full_name or 'коллега'}!\n\n"
        "Бот для учёта товаров, продаж и установок.\n"
        "Выберите действие в меню ниже.",
        reply_markup=main_menu(db_user.role),
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message, db_user: User | None):
    if not db_user:
        await message.answer("Ошибка авторизации. Попробуйте /start")
        return
    await message.answer("Главное меню:", reply_markup=main_menu(db_user.role))
