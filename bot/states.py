from aiogram.fsm.state import State, StatesGroup


class ProductForm(StatesGroup):
    category = State()
    name = State()
    description = State()
    price = State()
    stock = State()
    photo = State()


class ProductEditForm(StatesGroup):
    field = State()
    value = State()


class CategoryForm(StatesGroup):
    name = State()


class SellerForm(StatesGroup):
    telegram_id = State()


class ClientForm(StatesGroup):
    full_name = State()
    phone = State()


class ClientList(StatesGroup):
    search = State()


class SaleForm(StatesGroup):
    category = State()
    product = State()
    client_search = State()
    client_new_name = State()
    client_new_phone = State()
    amount = State()
    sale_date = State()
    installation_date = State()
    installation_time = State()


class InstallationForm(StatesGroup):
    sale_id = State()
    date = State()
    time = State()


class ShopperOnboarding(StatesGroup):
    full_name = State()
    phone = State()
    notes = State()


class OrderSubmit(StatesGroup):
    comment = State()


class OrderChatForm(StatesGroup):
    order_id = State()
    message = State()


class OrderNotesForm(StatesGroup):
    notes = State()


class OrderInstallationForm(StatesGroup):
    date = State()
    time = State()


class OrderSearchForm(StatesGroup):
    order_id = State()
