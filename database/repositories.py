from datetime import date
from decimal import Decimal
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bot.utils.time import tomsk_today
from database.enums import (
    ACTIVE_ORDER_STATUSES,
    OrderRequestStatus,
    SaleStatus,
    UserRole,
)
from database.models import (
    CartItem,
    Category,
    Client,
    OrderMessage,
    OrderRequest,
    OrderRequestItem,
    Product,
    Sale,
    User,
)


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    async def get_or_create(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str | None,
        default_role: UserRole = UserRole.CLIENT,
    ) -> User:
        user = await self.get_by_telegram_id(telegram_id)
        if user:
            user.username = username
            user.full_name = full_name
            await self.session.commit()
            return user
        user = User(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name,
            role=default_role,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def list_sellers(self) -> list[User]:
        result = await self.session.execute(
            select(User)
            .where(User.role == UserRole.SELLER, User.is_active.is_(True))
            .order_by(User.full_name)
        )
        return list(result.scalars().all())

    async def set_role(self, telegram_id: int, role: UserRole) -> User | None:
        user = await self.get_by_telegram_id(telegram_id)
        if not user:
            return None
        user.role = role
        user.is_active = True
        await self.session.commit()
        return user

    async def deactivate(self, user_id: int) -> bool:
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if not user or user.role == UserRole.ADMIN:
            return False
        user.is_active = False
        await self.session.commit()
        return True

    async def complete_shopper_profile(
        self,
        user_id: int,
        *,
        name: str,
        phone: str,
        notes: str | None = None,
    ) -> User | None:
        user = await self.session.get(User, user_id)
        if not user:
            return None
        user.shopper_name = name
        user.shopper_phone = phone
        user.shopper_address = None
        user.shopper_notes = notes
        user.profile_completed = True
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def list_staff_telegram_ids(self) -> list[int]:
        result = await self.session.execute(
            select(User.telegram_id).where(
                User.is_active.is_(True),
                User.role.in_([UserRole.ADMIN, UserRole.SELLER]),
            )
        )
        return list(result.scalars().all())


class CategoryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_all(self) -> list[Category]:
        result = await self.session.execute(
            select(Category).order_by(Category.sort_order, Category.name)
        )
        return list(result.scalars().all())

    async def get(self, category_id: int) -> Category | None:
        return await self.session.get(Category, category_id)

    async def create(self, name: str, sort_order: int = 0) -> Category:
        cat = Category(name=name, sort_order=sort_order)
        self.session.add(cat)
        await self.session.commit()
        await self.session.refresh(cat)
        return cat


class ProductRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_by_category(
        self, category_id: int, active_only: bool = True
    ) -> list[Product]:
        q = select(Product).where(Product.category_id == category_id)
        if active_only:
            q = q.where(Product.is_active.is_(True))
        q = q.order_by(Product.name)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_with_category(self, product_id: int) -> Product | None:
        result = await self.session.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.id == product_id)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        category_id: int,
        name: str,
        description: str | None,
        price: Decimal,
        photo_file_id: str | None,
        stock_quantity: int,
    ) -> Product:
        product = Product(
            category_id=category_id,
            name=name,
            description=description,
            price=price,
            photo_file_id=photo_file_id,
            stock_quantity=stock_quantity,
        )
        self.session.add(product)
        await self.session.commit()
        await self.session.refresh(product)
        return product

    async def update(self, product_id: int, **kwargs) -> Product | None:
        product = await self.session.get(Product, product_id)
        if not product:
            return None
        for key, value in kwargs.items():
            if hasattr(product, key) and value is not None:
                setattr(product, key, value)
        await self.session.commit()
        await self.session.refresh(product)
        return product

    async def delete_soft(self, product_id: int) -> bool:
        product = await self.session.get(Product, product_id)
        if not product:
            return False
        product.is_active = False
        await self.session.commit()
        return True

    async def low_stock(self, threshold: int = 3) -> list[Product]:
        result = await self.session.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(
                Product.is_active.is_(True),
                Product.stock_quantity <= threshold,
            )
            .order_by(Product.stock_quantity)
        )
        return list(result.scalars().all())


class ClientRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def search(self, query: str, limit: int = 20) -> list[Client]:
        pattern = f"%{query}%"
        conditions = Client.full_name.ilike(pattern) | Client.phone.ilike(
            pattern
        )
        digits = re.sub(r"\D", "", query)
        if len(digits) >= 10:
            if len(digits) == 11 and digits[0] in "78":
                digits = digits[1:]
            if len(digits) == 10:
                conditions = conditions | Client.phone.ilike(f"%{digits}%")
        result = await self.session.execute(
            select(Client)
            .where(conditions)
            .order_by(Client.full_name)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get(self, client_id: int) -> Client | None:
        return await self.session.get(Client, client_id)

    async def create(
        self,
        full_name: str,
        phone: str | None,
        address: str | None,
        created_by_id: int | None,
        notes: str | None = None,
    ) -> Client:
        client = Client(
            full_name=full_name,
            phone=phone,
            address=address,
            created_by_id=created_by_id,
            notes=notes,
        )
        self.session.add(client)
        await self.session.commit()
        await self.session.refresh(client)
        return client

    async def find_or_create_for_shopper(
        self, user: User, created_by_id: int
    ) -> Client:
        if user.shopper_phone:
            found = await self.search(user.shopper_phone, limit=1)
            if found:
                return found[0]
        name = user.shopper_name or user.full_name or "Клиент"
        return await self.create(
            full_name=name,
            phone=user.shopper_phone,
            address=user.shopper_address,
            created_by_id=created_by_id,
            notes=user.shopper_notes,
        )


class SaleRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_sale(
        self,
        product_id: int,
        client_id: int,
        seller_id: int,
        amount: Decimal,
        sale_date: date,
        installation_date: date | None = None,
        installation_time: str | None = None,
        notes: str | None = None,
    ) -> Sale | None:
        product = await self.session.get(Product, product_id)
        if not product or product.stock_quantity < 1:
            return None
        product.stock_quantity -= 1
        status = SaleStatus.SCHEDULED if installation_date else SaleStatus.NEW
        sale = Sale(
            product_id=product_id,
            client_id=client_id,
            seller_id=seller_id,
            amount=amount,
            sale_date=sale_date,
            installation_date=installation_date,
            installation_time=installation_time,
            status=status,
            notes=notes,
        )
        self.session.add(sale)
        await self.session.commit()
        await self.session.refresh(sale)
        return sale

    async def create_sales_from_order(
        self,
        order: OrderRequest,
        client_id: int,
        seller_id: int,
    ) -> tuple[bool, str | None]:
        """Register sales and decrement stock on client order completion."""
        sale_date = tomsk_today()
        notes = f"Заявка №{order.id}"
        inst_date = order.installation_date
        inst_time = order.installation_time
        sale_status = (
            SaleStatus.SCHEDULED
            if order.status == OrderRequestStatus.INSTALLATION_SCHEDULED
            and inst_date
            else SaleStatus.NEW
        )

        for item in order.items:
            product = await self.session.get(Product, item.product_id)
            stock = product.stock_quantity if product else 0
            if not product or stock < item.quantity:
                return False, (
                    f"Недостаточно «{item.product_name}» на складе "
                    f"(нужно {item.quantity}, есть {stock})"
                )
            product.stock_quantity -= item.quantity
            self.session.add(
                Sale(
                    product_id=item.product_id,
                    client_id=client_id,
                    seller_id=seller_id,
                    amount=item.unit_price * item.quantity,
                    sale_date=sale_date,
                    installation_date=inst_date,
                    installation_time=inst_time,
                    status=sale_status,
                    notes=notes,
                )
            )
        await self.session.commit()
        return True, None

    async def upcoming_installations(
        self, from_date: date | None = None
    ) -> list[Sale]:
        d = from_date or tomsk_today()
        result = await self.session.execute(
            select(Sale)
            .options(
                selectinload(Sale.product),
                selectinload(Sale.client),
                selectinload(Sale.seller),
            )
            .where(
                Sale.installation_date.is_not(None),
                Sale.installation_date >= d,
                Sale.status.in_([SaleStatus.NEW, SaleStatus.SCHEDULED]),
            )
            .order_by(Sale.installation_date, Sale.installation_time)
        )
        return list(result.scalars().all())

    async def set_installation(
        self,
        sale_id: int,
        installation_date: date,
        installation_time: str | None,
    ) -> Sale | None:
        sale = await self.session.get(Sale, sale_id)
        if not sale:
            return None
        sale.installation_date = installation_date
        sale.installation_time = installation_time
        sale.status = SaleStatus.SCHEDULED
        await self.session.commit()
        return sale

    async def list_orders(
        self,
        offset: int = 0,
        limit: int = 8,
        search: str | None = None,
    ) -> list[Sale]:
        q = (
            select(Sale)
            .options(selectinload(Sale.client), selectinload(Sale.product))
            .join(Client, Sale.client_id == Client.id)
        )
        if search:
            pattern = f"%{search}%"
            conditions = Client.full_name.ilike(pattern) | Client.phone.ilike(
                pattern
            )
            digits = re.sub(r"\D", "", search)
            if len(digits) >= 10:
                if len(digits) == 11 and digits[0] in "78":
                    digits = digits[1:]
                if len(digits) == 10:
                    conditions = conditions | Client.phone.ilike(f"%{digits}%")
            q = q.where(conditions)
        q = (
            q.order_by(Sale.sale_date.desc(), Sale.id.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def count_orders(self, search: str | None = None) -> int:
        q = select(func.count(Sale.id)).join(
            Client, Sale.client_id == Client.id
        )
        if search:
            pattern = f"%{search}%"
            conditions = Client.full_name.ilike(pattern) | Client.phone.ilike(
                pattern
            )
            digits = re.sub(r"\D", "", search)
            if len(digits) >= 10:
                if len(digits) == 11 and digits[0] in "78":
                    digits = digits[1:]
                if len(digits) == 10:
                    conditions = conditions | Client.phone.ilike(f"%{digits}%")
            q = q.where(conditions)
        result = await self.session.execute(q)
        return int(result.scalar_one() or 0)

    async def stats_summary(self) -> dict:
        total_sales = await self.session.execute(
            select(
                func.count(Sale.id), func.coalesce(func.sum(Sale.amount), 0)
            )
        )
        count, revenue = total_sales.one()

        popular = await self.session.execute(
            select(Product.name, func.count(Sale.id).label("cnt"))
            .join(Product, Sale.product_id == Product.id)
            .group_by(Product.id, Product.name)
            .order_by(func.count(Sale.id).desc())
            .limit(5)
        )
        return {
            "total_count": count or 0,
            "total_revenue": revenue or Decimal(0),
            "popular": list(popular.all()),
        }


class CartRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_items(self, user_id: int) -> list[CartItem]:
        result = await self.session.execute(
            select(CartItem)
            .options(
                selectinload(CartItem.product).selectinload(Product.category)
            )
            .where(CartItem.user_id == user_id)
            .order_by(CartItem.id)
        )
        return list(result.scalars().all())

    async def add(
        self, user_id: int, product_id: int, qty: int = 1
    ) -> CartItem:
        result = await self.session.execute(
            select(CartItem).where(
                CartItem.user_id == user_id,
                CartItem.product_id == product_id,
            )
        )
        item = result.scalar_one_or_none()
        if item:
            item.quantity += qty
        else:
            item = CartItem(
                user_id=user_id, product_id=product_id, quantity=qty
            )
            self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def set_quantity(
        self, user_id: int, product_id: int, quantity: int
    ) -> bool:
        result = await self.session.execute(
            select(CartItem).where(
                CartItem.user_id == user_id,
                CartItem.product_id == product_id,
            )
        )
        item = result.scalar_one_or_none()
        if not item:
            return False
        if quantity <= 0:
            await self.session.delete(item)
        else:
            item.quantity = quantity
        await self.session.commit()
        return True

    async def clear(self, user_id: int) -> None:
        result = await self.session.execute(
            select(CartItem).where(CartItem.user_id == user_id)
        )
        for item in result.scalars().all():
            await self.session.delete(item)
        await self.session.commit()

    async def total_amount(self, user_id: int) -> Decimal:
        items = await self.list_items(user_id)
        return sum((i.product.price * i.quantity for i in items), Decimal(0))

    async def count_items(self, user_id: int) -> int:
        result = await self.session.execute(
            select(func.coalesce(func.sum(CartItem.quantity), 0)).where(
                CartItem.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)


class OrderRequestRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_from_cart(
        self,
        user_id: int,
        cart_items: list[CartItem],
        client_comment: str | None = None,
    ) -> OrderRequest:
        order = OrderRequest(user_id=user_id, client_comment=client_comment)
        self.session.add(order)
        await self.session.flush()
        for ci in cart_items:
            self.session.add(
                OrderRequestItem(
                    order_request_id=order.id,
                    product_id=ci.product_id,
                    product_name=ci.product.name,
                    quantity=ci.quantity,
                    unit_price=ci.product.price,
                )
            )
        await self.session.commit()
        return await self.get(order.id)

    async def get(self, order_id: int) -> OrderRequest | None:
        result = await self.session.execute(
            select(OrderRequest)
            .options(
                selectinload(OrderRequest.items).selectinload(
                    OrderRequestItem.product
                ),
                selectinload(OrderRequest.user),
                selectinload(OrderRequest.assigned_to),
                selectinload(OrderRequest.messages).selectinload(
                    OrderMessage.sender
                ),
            )
            .where(OrderRequest.id == order_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self, user_id: int, limit: int = 10
    ) -> list[OrderRequest]:
        result = await self.session.execute(
            select(OrderRequest)
            .options(selectinload(OrderRequest.items))
            .where(OrderRequest.user_id == user_id)
            .order_by(OrderRequest.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_pending(
        self, offset: int = 0, limit: int = 5
    ) -> list[OrderRequest]:
        result = await self.session.execute(
            select(OrderRequest)
            .options(
                selectinload(OrderRequest.items),
                selectinload(OrderRequest.user),
            )
            .where(OrderRequest.status.in_(ACTIVE_ORDER_STATUSES))
            .order_by(OrderRequest.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_pending(self) -> int:
        result = await self.session.execute(
            select(func.count(OrderRequest.id)).where(
                OrderRequest.status.in_(ACTIVE_ORDER_STATUSES)
            )
        )
        return int(result.scalar_one() or 0)

    async def count_active(self) -> int:
        return await self.count_pending()

    async def assign(
        self, order_id: int, staff_id: int
    ) -> OrderRequest | None:
        order = await self.get(order_id)
        if not order:
            return None
        order.assigned_to_id = staff_id
        order.status = OrderRequestStatus.IN_PROGRESS
        await self.session.commit()
        return await self.get(order_id)

    async def set_status(
        self, order_id: int, status: OrderRequestStatus
    ) -> OrderRequest | None:
        order = await self.session.get(OrderRequest, order_id)
        if not order:
            return None
        order.status = status
        await self.session.commit()
        return await self.get(order_id)

    async def set_staff_notes(
        self, order_id: int, notes: str | None
    ) -> OrderRequest | None:
        order = await self.session.get(OrderRequest, order_id)
        if not order:
            return None
        order.staff_notes = notes.strip() if notes else None
        await self.session.commit()
        return await self.get(order_id)

    async def set_installation(
        self,
        order_id: int,
        installation_date: date,
        installation_time: str | None,
    ) -> OrderRequest | None:
        order = await self.session.get(OrderRequest, order_id)
        if not order:
            return None
        order.installation_date = installation_date
        order.installation_time = installation_time
        order.status = OrderRequestStatus.INSTALLATION_SCHEDULED
        order.client_install_reminder_for = None
        await self.session.commit()
        return await self.get(order_id)

    async def set_no_installation(self, order_id: int) -> OrderRequest | None:
        order = await self.session.get(OrderRequest, order_id)
        if not order:
            return None
        order.installation_date = None
        order.installation_time = None
        order.status = OrderRequestStatus.NO_INSTALLATION
        await self.session.commit()
        return await self.get(order_id)

    async def list_installations_between(
        self, from_date: date, to_date: date
    ) -> list[OrderRequest]:
        result = await self.session.execute(
            select(OrderRequest)
            .options(
                selectinload(OrderRequest.user),
                selectinload(OrderRequest.items),
                selectinload(OrderRequest.assigned_to),
            )
            .where(
                OrderRequest.status
                == OrderRequestStatus.INSTALLATION_SCHEDULED,
                OrderRequest.installation_date.is_not(None),
                OrderRequest.installation_date >= from_date,
                OrderRequest.installation_date <= to_date,
            )
            .order_by(
                OrderRequest.installation_date, OrderRequest.installation_time
            )
        )
        return list(result.scalars().all())

    async def orders_installation_on(self, target: date) -> list[OrderRequest]:
        return await self.list_installations_between(target, target)

    async def orders_stale_for_staff(
        self, hours: int = 24
    ) -> list[OrderRequest]:
        from datetime import datetime, timedelta, timezone

        result = await self.session.execute(
            select(OrderRequest)
            .options(
                selectinload(OrderRequest.user),
                selectinload(OrderRequest.messages).selectinload(
                    OrderMessage.sender
                ),
            )
            .where(OrderRequest.status.in_(ACTIVE_ORDER_STATUSES))
        )
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        stale: list[OrderRequest] = []
        for order in result.scalars().all():
            if not order.messages:
                continue
            last = order.messages[-1]
            if last.sender.role != UserRole.CLIENT:
                continue
            ts = last.created_at
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            if ts <= cutoff:
                stale.append(order)
        return stale

    async def list_recent(self, days: int = 7) -> list[OrderRequest]:
        from datetime import datetime, timedelta, timezone

        since = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self.session.execute(
            select(OrderRequest)
            .options(
                selectinload(OrderRequest.user),
                selectinload(OrderRequest.items),
            )
            .where(OrderRequest.created_at >= since)
            .order_by(OrderRequest.created_at.desc())
        )
        return list(result.scalars().all())


class OrderMessageRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(
        self, order_id: int, sender_id: int, text: str
    ) -> OrderMessage:
        msg = OrderMessage(
            order_request_id=order_id, sender_id=sender_id, text=text.strip()
        )
        self.session.add(msg)
        await self.session.commit()
        await self.session.refresh(msg)
        result = await self.session.execute(
            select(OrderMessage)
            .options(selectinload(OrderMessage.sender))
            .where(OrderMessage.id == msg.id)
        )
        return result.scalar_one()

    async def list_for_order(
        self, order_id: int, limit: int = 50
    ) -> list[OrderMessage]:
        result = await self.session.execute(
            select(OrderMessage)
            .options(selectinload(OrderMessage.sender))
            .where(OrderMessage.order_request_id == order_id)
            .order_by(OrderMessage.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())
