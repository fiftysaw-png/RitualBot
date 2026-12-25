from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, pg_enum
from database.enums import OrderRequestStatus, SaleStatus, UserRole


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, index=True
    )
    username: Mapped[str | None] = mapped_column(String(64))
    full_name: Mapped[str | None] = mapped_column(String(128))
    role: Mapped[UserRole] = mapped_column(
        pg_enum(UserRole), default=UserRole.CLIENT
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    shopper_name: Mapped[str | None] = mapped_column(String(128))
    shopper_phone: Mapped[str | None] = mapped_column(String(10))
    shopper_address: Mapped[str | None] = mapped_column(String(256))
    shopper_notes: Mapped[str | None] = mapped_column(Text)
    profile_completed: Mapped[bool] = mapped_column(default=False)

    sales: Mapped[list["Sale"]] = relationship(back_populates="seller")
    cart_items: Mapped[list["CartItem"]] = relationship(back_populates="user")
    order_requests: Mapped[list["OrderRequest"]] = relationship(
        back_populates="user",
        foreign_keys="OrderRequest.user_id",
    )
    assigned_orders: Mapped[list["OrderRequest"]] = relationship(
        back_populates="assigned_to",
        foreign_keys="OrderRequest.assigned_to_id",
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    sort_order: Mapped[int] = mapped_column(default=0)

    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    name: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    photo_file_id: Mapped[str | None] = mapped_column(String(256))
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(default=True)

    category: Mapped["Category"] = relationship(back_populates="products")
    sales: Mapped[list["Sale"]] = relationship(back_populates="product")


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(128))
    phone: Mapped[str | None] = mapped_column(String(32))
    address: Mapped[str | None] = mapped_column(String(256))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    sales: Mapped[list["Sale"]] = relationship(back_populates="client")


class Sale(Base):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    sale_date: Mapped[date] = mapped_column(
        Date, server_default=func.current_date()
    )
    installation_date: Mapped[date | None] = mapped_column(Date)
    installation_time: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[SaleStatus] = mapped_column(
        pg_enum(SaleStatus), default=SaleStatus.NEW
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    product: Mapped["Product"] = relationship(back_populates="sales")
    client: Mapped["Client"] = relationship(back_populates="sales")
    seller: Mapped["User"] = relationship(back_populates="sales")


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)

    user: Mapped["User"] = relationship(back_populates="cart_items")
    product: Mapped["Product"] = relationship()


class OrderRequest(Base):
    __tablename__ = "order_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[OrderRequestStatus] = mapped_column(
        pg_enum(OrderRequestStatus), default=OrderRequestStatus.PENDING
    )
    client_comment: Mapped[str | None] = mapped_column(Text)
    staff_notes: Mapped[str | None] = mapped_column(Text)
    installation_date: Mapped[date | None] = mapped_column(Date)
    installation_time: Mapped[str | None] = mapped_column(String(16))
    client_install_reminder_for: Mapped[date | None] = mapped_column(Date)
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(
        back_populates="order_requests", foreign_keys=[user_id]
    )
    assigned_to: Mapped["User | None"] = relationship(
        back_populates="assigned_orders", foreign_keys=[assigned_to_id]
    )
    items: Mapped[list["OrderRequestItem"]] = relationship(
        back_populates="order_request"
    )
    messages: Mapped[list["OrderMessage"]] = relationship(
        back_populates="order_request",
        order_by="OrderMessage.created_at",
    )


class OrderMessage(Base):
    """Сообщения в переписке по конкретной заявке.

    Отдельный диалог на каждую заявку.
    """

    __tablename__ = "order_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_request_id: Mapped[int] = mapped_column(
        ForeignKey("order_requests.id"), index=True
    )
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    order_request: Mapped["OrderRequest"] = relationship(
        back_populates="messages"
    )
    sender: Mapped["User"] = relationship()


class OrderRequestItem(Base):
    __tablename__ = "order_request_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_request_id: Mapped[int] = mapped_column(
        ForeignKey("order_requests.id")
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(128))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    order_request: Mapped["OrderRequest"] = relationship(
        back_populates="items"
    )
    product: Mapped["Product"] = relationship()
