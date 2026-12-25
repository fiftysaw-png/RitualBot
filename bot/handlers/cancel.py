from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.keyboards.common import main_menu
from database.models import User

router = Router()


@router.message(F.text == "❌ Отмена")
async def global_cancel(message: Message, state: FSMContext, db_user: User):
    await state.clear()
    await message.answer(
        "Действие отменено.", reply_markup=main_menu(db_user.role)
    )
