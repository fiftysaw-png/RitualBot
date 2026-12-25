from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import (
    CallbackQuery,
    Message,
    TelegramObject,
    Update,
    User as TgUser,
)

from bot.config import settings
from database.enums import UserRole
from database.repositories import UserRepository


def _extract_tg_user(event: TelegramObject) -> TgUser | None:
    if isinstance(event, Message):
        return event.from_user
    if isinstance(event, CallbackQuery):
        return event.from_user
    if isinstance(event, Update):
        if event.message:
            return event.message.from_user
        if event.edited_message:
            return event.edited_message.from_user
        if event.callback_query:
            return event.callback_query.from_user
    return None


class AuthMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user = _extract_tg_user(event)

        if tg_user and "session" in data:
            session = data["session"]
            repo = UserRepository(session)
            default_role = (
                UserRole.ADMIN
                if tg_user.id == settings.admin_telegram_id
                else UserRole.CLIENT
            )
            user = await repo.get_or_create(
                tg_user.id, tg_user.username, tg_user.full_name, default_role
            )
            if (
                tg_user.id == settings.admin_telegram_id
                and user.role != UserRole.ADMIN
            ):
                user = await repo.set_role(tg_user.id, UserRole.ADMIN) or user
            data["db_user"] = user
        else:
            data["db_user"] = None

        return await handler(event, data)
