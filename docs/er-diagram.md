# ER-диаграмма базы данных RitualBot

**Готовый рисунок для ВКР (PNG):** [er-diagram.png](er-diagram.png)

**Редактируемая схема (Mermaid):** этот файл и [er-diagram.mmd](er-diagram.mmd) — открыть в VS Code (расширение Mermaid) или на [mermaid.live](https://mermaid.live).

## Рисунок 1. Общая схема связей (9 таблиц)

```mermaid
erDiagram
    categories ||--o{ products : "1:N"
    users ||--o{ cart_items : "корзина"
    users ||--o{ order_requests : "заявки клиента"
    users ||--o{ order_requests : "назначен менеджер"
    users ||--o{ sales : "продавец"
    users ||--o{ order_messages : "отправитель"
    users |o--o{ clients : "создал карточку"
    products ||--o{ cart_items : ""
    products ||--o{ sales : ""
    products ||--o{ order_request_items : ""
    clients ||--o{ sales : "покупатель CRM"
    order_requests ||--|{ order_request_items : "состав"
    order_requests ||--o{ order_messages : "переписка"

    categories {
        int id PK
        string name UK
        int sort_order
    }

    products {
        int id PK
        int category_id FK
        string name
        decimal price
        int stock_quantity
        bool is_active
    }

    users {
        int id PK
        bigint telegram_id UK
        enum role
        string shopper_name
        string shopper_phone
        bool profile_completed
    }

    clients {
        int id PK
        string full_name
        string phone
        int created_by_id FK
    }

    sales {
        int id PK
        int product_id FK
        int client_id FK
        int seller_id FK
        decimal amount
        date sale_date
        date installation_date
        enum status
    }

    cart_items {
        int id PK
        int user_id FK
        int product_id FK
        int quantity
    }

    order_requests {
        int id PK
        int user_id FK
        int assigned_to_id FK
        enum status
        text staff_notes
        date installation_date
    }

    order_request_items {
        int id PK
        int order_request_id FK
        int product_id FK
        string product_name
        int quantity
        decimal unit_price
    }

    order_messages {
        int id PK
        int order_request_id FK
        int sender_id FK
        text text
        datetime created_at
    }
```

## Рисунок 2. Два контура данных

```mermaid
flowchart TB
    subgraph catalog["Каталог и склад"]
        CAT[categories]
        PRD[products]
        CAT --> PRD
    end

    subgraph b2c["Онлайн-заявки в боте"]
        U1[users CLIENT]
        CART[cart_items]
        ORD[order_requests]
        ORI[order_request_items]
        MSG[order_messages]
        U1 --> CART --> PRD
        U1 --> ORD --> ORI --> PRD
        ORD --> MSG --> U1
    end

    subgraph crm["Учёт продаж"]
        U2[users SELLER/ADMIN]
        CL[clients]
        SAL[sales]
        U2 --> SAL
        CL --> SAL
        PRD --> SAL
    end

    ORD -.->|"завершение заявки"| SAL
    ORD -.->|"find_or_create"| CL
```

## Легенда связей

| Обозначение | Смысл |
|-------------|--------|
| `users` → `order_requests` (user_id) | Покупатель оформил заявку |
| `users` → `order_requests` (assigned_to_id) | Менеджер ведёт заявку |
| `order_requests` → `sales` | Логическая связь при «Завершить» (в БД FK нет, в `notes` — № заявки) |
| `users` ≠ `clients` | Telegram-аккаунт и карточка CRM — разные сущности |
