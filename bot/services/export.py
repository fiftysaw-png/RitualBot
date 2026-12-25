import io
from datetime import date, timedelta
from decimal import Decimal

from aiogram.types import BufferedInputFile
from openpyxl import Workbook
from sqlalchemy import select

from database.models import Product, Sale
from database.repositories import OrderRequestRepository, SaleRepository
from database.session import async_session
from sqlalchemy.orm import selectinload


async def build_weekly_report() -> BufferedInputFile:
    since = date.today() - timedelta(days=7)
    wb = Workbook()

    async with async_session() as session:
        # Продажи
        ws_sales = wb.active
        ws_sales.title = "Продажи"
        ws_sales.append(
            ["ID", "Дата", "Товар", "Клиент", "Сумма", "Установка", "Продавец", "Примечание"]
        )
        sales_result = await session.execute(
            select(Sale)
            .options(
                selectinload(Sale.product),
                selectinload(Sale.client),
                selectinload(Sale.seller),
            )
            .where(Sale.sale_date >= since)
            .order_by(Sale.sale_date.desc())
        )
        for s in sales_result.scalars().all():
            inst = ""
            if s.installation_date:
                inst = s.installation_date.strftime("%d.%m.%Y")
                if s.installation_time:
                    inst += f" {s.installation_time}"
            ws_sales.append(
                [
                    s.id,
                    s.sale_date.strftime("%d.%m.%Y"),
                    s.product.name if s.product else "—",
                    s.client.full_name if s.client else "—",
                    float(s.amount),
                    inst,
                    s.seller.full_name or s.seller.username if s.seller else "—",
                    s.notes or "",
                ]
            )

        # Заявки
        ws_orders = wb.create_sheet("Заявки")
        ws_orders.append(
            [
                "№",
                "Создана",
                "Статус",
                "Клиент",
                "Телефон",
                "Сумма",
                "Установка",
                "Заметки staff",
            ]
        )
        orders = await OrderRequestRepository(session).list_recent(days=7)
        for o in orders:
            total = sum(i.unit_price * i.quantity for i in o.items)
            inst = ""
            if o.installation_date:
                inst = o.installation_date.strftime("%d.%m.%Y")
                if o.installation_time:
                    inst += f" {o.installation_time}"
            ws_orders.append(
                [
                    o.id,
                    o.created_at.strftime("%d.%m.%Y %H:%M"),
                    o.status.value,
                    o.user.shopper_name or o.user.full_name or "—",
                    o.user.shopper_phone or "—",
                    float(total),
                    inst,
                    (o.staff_notes or "")[:500],
                ]
            )

        # Остатки
        ws_stock = wb.create_sheet("Остатки")
        ws_stock.append(["ID", "Категория", "Товар", "Цена", "Остаток", "Активен"])
        products_result = await session.execute(
            select(Product).options(selectinload(Product.category)).order_by(Product.name)
        )
        for p in products_result.scalars().all():
            ws_stock.append(
                [
                    p.id,
                    p.category.name if p.category else "—",
                    p.name,
                    float(p.price),
                    p.stock_quantity,
                    "да" if p.is_active else "нет",
                ]
            )

        stats = await SaleRepository(session).stats_summary()

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"ritual_report_{date.today().strftime('%Y-%m-%d')}.xlsx"
    return BufferedInputFile(buf.read(), filename=filename)
