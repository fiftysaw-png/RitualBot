from database.enums import OrderRequestStatus
from database.models import OrderRequest

ORDER_STATUS_LABELS: dict[OrderRequestStatus, str] = {
    OrderRequestStatus.PENDING: "⏳ Ожидает обработки",
    OrderRequestStatus.IN_PROGRESS: "🔄 В работе",
    OrderRequestStatus.INSTALLATION_SCHEDULED: "📅 Установка назначена",
    OrderRequestStatus.NO_INSTALLATION: "📦 Без установки",
    OrderRequestStatus.COMPLETED: "✅ Выполнена",
    OrderRequestStatus.CANCELLED: "❌ Отменена",
}

CLIENT_STATUS_MESSAGES: dict[OrderRequestStatus, str] = {
    OrderRequestStatus.PENDING: (
        "⏳ <b>Заявка №{order_id}</b>\n\nПринята, ожидает обработки менеджером."
    ),
    OrderRequestStatus.IN_PROGRESS: (
        "🔄 <b>Заявка №{order_id}</b>\n\n"
        "В работе. Менеджер свяжется с вами в переписке."
    ),
    OrderRequestStatus.INSTALLATION_SCHEDULED: (
        "📅 <b>Заявка №{order_id}</b>\n\n"
        "Назначена установка: <b>{install_date}{install_time}</b>.\n"
        "Если планы изменились — напишите в переписке по заявке."
    ),
    OrderRequestStatus.NO_INSTALLATION: (
        "📦 <b>Заявка №{order_id}</b>\n\n"
        "Установка не требуется (по согласованию). "
        "Заявка продолжает обрабатываться."
    ),
    OrderRequestStatus.COMPLETED: (
        "✅ <b>Заявка №{order_id}</b>\n\nВыполнена. Спасибо за заказ!"
    ),
    OrderRequestStatus.CANCELLED: (
        "❌ <b>Заявка №{order_id}</b>\n\n"
        "Отменена. По вопросам оформите новую заявку в боте."
    ),
}


def format_installation_datetime(order: OrderRequest) -> tuple[str, str]:
    d = (
        order.installation_date.strftime("%d.%m.%Y")
        if order.installation_date
        else "—"
    )
    t = f" в {order.installation_time}" if order.installation_time else ""
    return d, t


def client_status_message(order: OrderRequest) -> str:
    template = CLIENT_STATUS_MESSAGES.get(
        order.status,
        "ℹ️ <b>Заявка №{order_id}</b>\n\nСтатус обновлён.",
    )
    inst_d, inst_t = format_installation_datetime(order)
    return template.format(
        order_id=order.id,
        install_date=inst_d,
        install_time=inst_t,
    )
