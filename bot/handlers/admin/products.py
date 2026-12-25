from decimal import Decimal, InvalidOperation



from aiogram import F, Router

from aiogram.filters import Command

from aiogram.fsm.context import FSMContext

from aiogram.types import Message



from bot.filters.role import RoleFilter

from bot.keyboards.common import cancel_kb, categories_kb, main_menu

from bot.states import ProductForm

from database.enums import UserRole

from database.repositories import CategoryRepository, ProductRepository

from database.models import User

from sqlalchemy.ext.asyncio import AsyncSession



router = Router()

router.message.filter(RoleFilter(UserRole.ADMIN))

PREFIX = "admin_prod"





async def start_add_product(message: Message, state: FSMContext, session: AsyncSession) -> bool:

    cats = await CategoryRepository(session).list_all()

    if not cats:

        await message.answer(

            "Сначала добавьте категорию: ⚙️ Админ-панель → ➕ Категория",

        )

        return False

    await state.set_state(ProductForm.category)

    await message.answer(

        "Выберите раздел для товара:",

        reply_markup=categories_kb(cats, PREFIX),

    )

    return True





@router.message(Command("add_product"))

async def cmd_add_product(message: Message, state: FSMContext, session: AsyncSession):

    await start_add_product(message, state, session)





@router.message(ProductForm.name, F.text != "❌ Отмена")

async def product_name(message: Message, state: FSMContext):

    await state.update_data(name=message.text.strip())

    await state.set_state(ProductForm.description)

    await message.answer("Описание (или «-» чтобы пропустить):", reply_markup=cancel_kb())





@router.message(ProductForm.description, F.text != "❌ Отмена")

async def product_desc(message: Message, state: FSMContext):

    desc = None if message.text.strip() == "-" else message.text.strip()

    await state.update_data(description=desc)

    await state.set_state(ProductForm.price)

    await message.answer("Цена в рублях (число):", reply_markup=cancel_kb())





@router.message(ProductForm.price, F.text != "❌ Отмена")

async def product_price(message: Message, state: FSMContext):

    try:

        price = Decimal(message.text.replace(",", ".").replace(" ", ""))

    except InvalidOperation:

        await message.answer("Введите корректную цену.")

        return

    await state.update_data(price=price)

    await state.set_state(ProductForm.stock)

    await message.answer("Количество на складе:", reply_markup=cancel_kb())





@router.message(ProductForm.stock, F.text != "❌ Отмена")

async def product_stock(message: Message, state: FSMContext):

    if not message.text.isdigit():

        await message.answer("Введите целое число.")

        return

    await state.update_data(stock=int(message.text))

    await state.set_state(ProductForm.photo)

    await message.answer(

        "Отправьте фото товара или «-» без фото:",

        reply_markup=cancel_kb(),

    )





@router.message(ProductForm.photo)

async def product_photo(

    message: Message, state: FSMContext, session: AsyncSession, db_user: User

):

    if message.text == "❌ Отмена":

        await state.clear()

        await message.answer("Отменено.", reply_markup=main_menu(db_user.role))

        return

    photo_id = None

    if message.photo:

        photo_id = message.photo[-1].file_id

    elif message.text and message.text.strip() != "-":

        await message.answer("Отправьте фото или «-».")

        return



    data = await state.get_data()

    await ProductRepository(session).create(

        category_id=data["category_id"],

        name=data["name"],

        description=data.get("description"),

        price=data["price"],

        photo_file_id=photo_id,

        stock_quantity=data["stock"],

    )

    await state.clear()

    await message.answer(

        f"Товар «{data['name']}» добавлен в каталог.\n\nПродолжить: ⚙️ Админ-панель",

        reply_markup=main_menu(db_user.role),

    )


