from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

from database.enums import UserRole
from database.models import User


class RoleFilter(BaseFilter):
    def __init__(self, *roles: UserRole):
        self.roles = roles

    async def __call__(
        self,
        event: TelegramObject,
        db_user: User | None = None,
    ) -> bool:
        if not db_user:
            return False
        return db_user.role in self.roles
