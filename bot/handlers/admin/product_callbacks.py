from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from bot.keyboards.common import cancel_kb
from bot.states import ProductForm

router = Router()
PREFIX = "admin_prod"


@router.callback_query(F.data.startswith(f"{PREFIX}:cat:"))
async def pick_category(callback: CallbackQuery, state: FSMContext):
    cat_id = int(callback.data.split(":")[-1])
    await state.update_data(category_id=cat_id)
    await state.set_state(ProductForm.name)
    await callback.message.edit_text("Название товара:")
    await callback.message.answer(
        "Введите название товара:", reply_markup=cancel_kb()
    )
    await callback.answer()


@router.callback_query(F.data == f"{PREFIX}:cancel")
async def cancel_add(callback: CallbackQuery, state: FSMContext):
    from bot.keyboards.admin import ADMIN_PANEL_TEXT, admin_panel_kb

    await state.clear()
    await callback.message.edit_text(
        "Добавление товара отменено.\n\n" + ADMIN_PANEL_TEXT,
        parse_mode="HTML",
        reply_markup=admin_panel_kb(),
    )
    await callback.answer()
