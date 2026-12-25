from aiogram import Router

from bot.handlers.admin import (
    categories,
    panel,
    product_callbacks,
    products,
    sellers,
    stats,
)

router = Router()
router.include_router(panel.router)
router.include_router(categories.router)
router.include_router(product_callbacks.router)
router.include_router(products.router)
router.include_router(sellers.router)
router.include_router(stats.router)
