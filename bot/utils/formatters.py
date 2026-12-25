from datetime import date
from decimal import Decimal

from database.enums import OrderRequestStatus, UserRole
from database.models import (
    CartItem,
    OrderMessage,
    OrderRequest,
    Product,
    Sale,
    User,
)
from bot.utils.order_status import (
    ORDER_STATUS_LABELS,
    format_installation_datetime,
)
from bot.utils.phone import format_ru_phone
from bot.utils.time import format_datetime


def format_product_for_shopper(p: Product) -> str:
    availability = "В наличии" if p.stock_quantity > 0 else "Под заказ"
    lines = [
        f"<b>{p.name}</b>",
        f"Категория: {p.category.name if p.category else '—'}",
        f"Цена: {p.price} ₽",
        f"{availability}",
    ]
    if p.description:
        lines.append(f"\n{p.description}")
    return "\n".join(lines)


def format_product(p: Product) -> str:
    lines = [
        f"<b>{p.name}</b>",
        f"Категория: {p.category.name if p.category else '—'}",
        f"Цена: {p.price} ₽",
        f"На складе: {p.stock_quantity} шт.",
    ]
    if p.description:
        lines.append(f"\n{p.description}")
    return "\n".join(lines)


def format_sale_installation(s: Sale) -> str:
    client = s.client
    product = s.product
    time_str = f" {s.installation_time}" if s.installation_time else ""
    phone = (
        format_ru_phone(client.phone)
        if client.phone and len(client.phone) == 10
        else (client.phone or "—")
    )
    return (
        f"📅 <b>{s.installation_date}{time_str}</b>\n"
        f"Клиент: {client.full_name}\n"
        f"Тел.: {phone}\n"
        f"Товар: {product.name}\n"
        f"Продавец: {s.seller.full_name or s.seller.username or '—'}"
    )


def format_money(amount: Decimal) -> str:
    return f"{amount:,.2f}".replace(",", " ").replace(".00", "") + " ₽"


def format_date(d: date | None) -> str:
    if not d:
        return "—"
    return d.strftime("%d.%m.%Y")


def format_client_order_line(sale: Sale) -> str:
    client = sale.client
    product = sale.product
    inst = format_date(sale.installation_date)
    qty = 1
    amount = format_money(sale.amount)
    return (
        f"{client.full_name} — {format_date(sale.sale_date)} — {inst} — "
        f"{product.name} ({qty} шт.) — {amount}"
    )


def format_clients_list(
    sales: list[Sale], *, page: int, total_pages: int, search: str | None
) -> str:
    header = "👤 <b>Клиенты и заказы</b>"
    if search:
        header += f"\n🔍 Поиск: <i>{search}</i>"
    header += f"\nСтр. {page + 1} из {total_pages}\n"
    if not sales:
        body = "Заказов не найдено." if search else "Пока нет заказов."
        return header + "\n" + body
    lines = [format_client_order_line(s) for s in sales]
    return header + "\n" + "\n".join(lines)


def format_cart(items: list[CartItem]) -> str:
    if not items:
        return "🛒 <b>Корзина пуста</b>\n\nДобавьте товары из каталога."
    lines = ["🛒 <b>Ваша корзина</b>\n"]
    total = Decimal(0)
    for item in items:
        subtotal = item.product.price * item.quantity
        total += subtotal
        lines.append(
            f"• {item.product.name} — {item.quantity} шт. "
            f"× {item.product.price} ₽ "
            f"= {format_money(subtotal)}"
        )
    lines.append(f"\n<b>Итого: {format_money(total)}</b>")
    lines.append(
        "\n<i>Цены ориентировочные. Менеджер уточнит детали после заявки.</i>"
    )
    return "\n".join(lines)


def format_order_request(
    order: OrderRequest, *, for_staff: bool = False
) -> str:
    user = order.user
    status = ORDER_STATUS_LABELS.get(order.status, order.status.value)
    lines = [
        f"📋 <b>Заявка №{order.id}</b> — {status}",
        f"Дата: {format_datetime(order.created_at)}",
    ]
    if for_staff:
        phone = (
            format_ru_phone(user.shopper_phone)
            if user.shopper_phone and len(user.shopper_phone) == 10
            else "—"
        )
        lines.extend(
            [
                f"Клиент: {user.shopper_name or user.full_name or '—'}",
                f"Тел.: {phone}",
            ]
        )
        if user.shopper_notes:
            lines.append(f"Пожелания: {user.shopper_notes}")
    lines.append("\n<b>Состав:</b>")
    total = Decimal(0)
    for item in order.items:
        subtotal = item.unit_price * item.quantity
        total += subtotal
        lines.append(
            f"• {item.product_name} — {item.quantity} шт. "
            f"× {item.unit_price} ₽ "
            f"= {format_money(subtotal)}"
        )
    lines.append(f"\n<b>Сумма: {format_money(total)}</b>")
    if order.client_comment:
        lines.append(f"\nКомментарий к заявке: {order.client_comment}")
    if for_staff and order.assigned_to:
        manager_name = (
            order.assigned_to.full_name
            or order.assigned_to.username
            or "—"
        )
        lines.append(f"\nМенеджер: {manager_name}")
    if (
        order.status == OrderRequestStatus.INSTALLATION_SCHEDULED
        and order.installation_date
    ):
        inst_d, inst_t = format_installation_datetime(order)
        lines.append(f"\n📅 Установка: <b>{inst_d}{inst_t}</b>")
    elif order.status == OrderRequestStatus.NO_INSTALLATION:
        lines.append("\n📦 Установка: не требуется")
    if for_staff and order.staff_notes:
        lines.append(
            "\n📝 <b>Заметки (только для сотрудников):</b>\n"
            f"{order.staff_notes}"
        )
    if for_staff:
        from bot.config import settings

        lines.append(
            f"\n🔗 Ссылка для клиента:\n"
            f"https://t.me/{settings.bot_username}?start=order_{order.id}"
        )
    return "\n".join(lines)


def format_order_installation_calendar(
    orders: list[OrderRequest], *, title: str
) -> str:
    if not orders:
        return f"<b>{title}</b>\n\nНет записей."
    lines = [f"<b>{title}</b>\n"]
    for o in orders:
        inst_d, inst_t = format_installation_datetime(o)
        name = o.user.shopper_name or o.user.full_name or "Клиент"
        total = sum(i.unit_price * i.quantity for i in o.items)
        lines.append(
            f"📅 <b>{inst_d}{inst_t}</b> — заявка №{o.id}\n"
            f"   {name} — {format_money(total)}"
        )
        if o.staff_notes:
            note = o.staff_notes[:80] + (
                "…" if len(o.staff_notes) > 80 else ""
            )
            lines.append(f"   📝 {note}")
    return "\n".join(lines)


def _sender_label(sender: User, *, for_staff: bool) -> str:
    if sender.role in (UserRole.ADMIN, UserRole.SELLER):
        return sender.full_name or sender.username or "Менеджер"
    return (
        "Вы"
        if not for_staff
        else (sender.shopper_name or sender.full_name or "Клиент")
    )


def format_order_chat(messages: list[OrderMessage], *, for_staff: bool) -> str:
    if not messages:
        return "💬 <b>Переписка</b>\n\nСообщений пока нет."
    lines = ["💬 <b>Переписка по заявке</b>\n"]
    for m in messages:
        who = _sender_label(m.sender, for_staff=for_staff)
        ts = format_datetime(m.created_at, "%d.%m %H:%M")
        lines.append(f"<b>{who}</b> ({ts}):\n{m.text}\n")
    return "\n".join(lines)


def format_my_orders_list(orders: list[OrderRequest]) -> str:
    if not orders:
        return (
            "📋 <b>Мои заявки</b>\n\n"
            "Пока нет заявок. Соберите корзину и оформите заказ."
        )
    lines = ["📋 <b>Мои заявки</b>\n"]
    for o in orders:
        status = ORDER_STATUS_LABELS.get(o.status, o.status.value)
        total = sum(i.unit_price * i.quantity for i in o.items)
        lines.append(
            f"№{o.id} — {status} — "
            f"{format_datetime(o.created_at, '%d.%m.%Y')} — "
            f"{format_money(total)}"
        )
    return "\n".join(lines)
