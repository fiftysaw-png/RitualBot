from aiogram import F, Router

from aiogram.filters import Command

from aiogram.fsm.context import FSMContext

from aiogram.types import Message



from bot.filters.role import RoleFilter

from bot.keyboards.common import cancel_kb, main_menu

from bot.states import CategoryForm

from database.enums import UserRole

from database.repositories import CategoryRepository

from database.models import User

from sqlalchemy.ext.asyncio import AsyncSession



router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN))





async def start_add_category(message: Message, state: FSMContext) -> None:

    await state.set_state(CategoryForm.name)

    await message.answer(

        "Введите название раздела (например: Памятники):",

        reply_markup=cancel_kb(),

    )





@router.message(Command("add_category"))

async def cmd_add_category(message: Message, state: FSMContext):

    await start_add_category(message, state)





@router.message(CategoryForm.name, F.text != "❌ Отмена")

async def add_category_name(message: Message, state: FSMContext, session: AsyncSession, db_user: User):

    name = message.text.strip()

    await CategoryRepository(session).create(name)

    await state.clear()

    await message.answer(

        f"Раздел «{name}» добавлен.\n\nПродолжить: ⚙️ Админ-панель",

        reply_markup=main_menu(db_user.role),

    )





@router.message(CategoryForm.name, F.text == "❌ Отмена")

async def cancel_category(message: Message, state: FSMContext, db_user: User):

    await state.clear()

    await message.answer("Отменено.", reply_markup=main_menu(db_user.role))


