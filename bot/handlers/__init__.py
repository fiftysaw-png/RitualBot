from aiogram import Router

from bot.handlers import (
    cancel,
    catalog,
    clients,
    installations,
    order_requests,
    sales,
    shop,
    shop_onboarding,
    start,
)
from bot.handlers.admin import router as admin_router


def setup_routers() -> Router:
    root = Router()
    root.include_router(start.router)
    root.include_router(shop_onboarding.router)
    root.include_router(shop.router)
    root.include_router(cancel.router)
    root.include_router(order_requests.router)
    root.include_router(catalog.router)
    root.include_router(admin_router)
    root.include_router(sales.router)
    root.include_router(installations.router)
    root.include_router(clients.router)
    return root
