from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.filters.role import RoleFilter
from bot.keyboards.common import cancel_kb, main_menu
from bot.states import ShopperOnboarding
from bot.utils.phone import PHONE_INVALID, PHONE_PROMPT, parse_ru_phone
from database.enums import UserRole
from database.repositories import UserRepository
from database.models import User
from sqlalchemy.ext.asyncio import AsyncSession

router = Router()
router.message.filter(RoleFilter(UserRole.CLIENT))


async def start_shopper_onboarding(
    message: Message, state: FSMContext
) -> None:
    await state.set_state(ShopperOnboarding.full_name)
    await message.answer(
        "👋 <b>Добро пожаловать!</b>\n\n"
        "Для оформления заявки заполните короткую анкету.\n\n"
        "Как к вам обращаться? (ФИО):",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )


@router.message(ShopperOnboarding.full_name, F.text != "❌ Отмена")
async def onboarding_name(message: Message, state: FSMContext):
    await state.update_data(shopper_name=message.text.strip())
    await state.set_state(ShopperOnboarding.phone)
    await message.answer(PHONE_PROMPT, reply_markup=cancel_kb())


@router.message(ShopperOnboarding.phone, F.text != "❌ Отмена")
async def onboarding_phone(message: Message, state: FSMContext):
    phone = parse_ru_phone(message.text)
    if not phone:
        await message.answer(PHONE_INVALID, reply_markup=cancel_kb())
        return
    await state.update_data(shopper_phone=phone)
    await state.set_state(ShopperOnboarding.notes)
    await message.answer(
        "Пожелания или вопросы (или «-» пропустить).\n"
        "Дату установки обсудите с менеджером после заявки:",
        reply_markup=cancel_kb(),
    )


@router.message(ShopperOnboarding.notes)
async def onboarding_finish(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer(
            "Анкета отменена. Нажмите /start, когда будете готовы.",
        )
        return
    notes = None if message.text.strip() == "-" else message.text.strip()
    data = await state.get_data()
    await UserRepository(session).complete_shopper_profile(
        db_user.id,
        name=data["shopper_name"],
        phone=data["shopper_phone"],
        notes=notes,
    )
    await state.clear()
    await message.answer(
        "✅ Спасибо! Анкета сохранена.\n\n"
        "Просматривайте каталог, добавляйте товары в корзину "
        "и отправьте заявку — "
        "менеджер свяжется с вами для консультации.",
        reply_markup=main_menu(UserRole.CLIENT),
    )
