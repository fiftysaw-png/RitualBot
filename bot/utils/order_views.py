from database.enums import ACTIVE_ORDER_STATUSES, OrderRequestStatus
from database.models import OrderRequest
from bot.utils.formatters import format_order_chat, format_order_request


def format_order_with_chat(order: OrderRequest, *, for_staff: bool) -> str:
    base = format_order_request(order, for_staff=for_staff)
    chat = format_order_chat(order.messages or [], for_staff=for_staff)
    return f"{base}\n\n{chat}"


def order_chat_allowed(order: OrderRequest) -> bool:
    return order.status in ACTIVE_ORDER_STATUSES


def order_can_complete(order: OrderRequest) -> bool:
    return order.status in ACTIVE_ORDER_STATUSES
