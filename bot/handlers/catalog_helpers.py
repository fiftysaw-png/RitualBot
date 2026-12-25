from aiogram.types import CallbackQuery, InputMediaPhoto

from aiogram.types import InlineKeyboardMarkup

from bot.keyboards.pagination import product_detail_kb, shop_product_detail_kb
from bot.utils.formatters import format_product, format_product_for_shopper
from database.models import Product


async def show_product_card(
    callback: CallbackQuery,
    product: Product,
    *,
    prefix: str,
    cat_id: int,
    idx: int,
    total: int,
    shopper: bool = False,
) -> None:
    text = (
        format_product_for_shopper(product)
        if shopper
        else format_product(product)
    )
    markup: InlineKeyboardMarkup
    if shopper:
        markup = shop_product_detail_kb(prefix, cat_id, idx, total, product.id)
    else:
        markup = product_detail_kb(prefix, cat_id, idx, total)
    msg = callback.message

    if product.photo_file_id:
        if msg.photo:
            await msg.edit_media(
                media=InputMediaPhoto(
                    media=product.photo_file_id,
                    caption=text,
                    parse_mode="HTML",
                ),
                reply_markup=markup,
            )
        else:
            await msg.delete()
            await callback.bot.send_photo(
                chat_id=msg.chat.id,
                photo=product.photo_file_id,
                caption=text,
                parse_mode="HTML",
                reply_markup=markup,
            )
    else:
        if msg.photo:
            await msg.delete()
            await callback.bot.send_message(
                chat_id=msg.chat.id,
                text=text,
                parse_mode="HTML",
                reply_markup=markup,
            )
        else:
            await msg.edit_text(text, parse_mode="HTML", reply_markup=markup)
