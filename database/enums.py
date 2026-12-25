import enum


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    SELLER = "seller"
    CLIENT = "client"


class SaleStatus(str, enum.Enum):
    NEW = "new"
    SCHEDULED = "scheduled"
    INSTALLED = "installed"
    CANCELLED = "cancelled"


class OrderRequestStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    INSTALLATION_SCHEDULED = "installation_scheduled"
    NO_INSTALLATION = "no_installation"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


ACTIVE_ORDER_STATUSES = (
    OrderRequestStatus.PENDING,
    OrderRequestStatus.IN_PROGRESS,
    OrderRequestStatus.INSTALLATION_SCHEDULED,
    OrderRequestStatus.NO_INSTALLATION,
)
