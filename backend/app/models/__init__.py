"""Export all SQLAlchemy ORM models for Alembic metadata discovery."""

from app.models.backup import BackupRun
from app.models.festival import FestivalTheme
from app.models.ingredient import IngredientEntry, StorySection
from app.models.homepage import (
    HomeBanner,
    HomeVideo,
    TickerItem,
)
from app.models.page import CustomPage
from app.models.spin_wheel import SpinWheelConfig, SpinWheelEntry, SpinWheelSlice
from app.models.operations import (
    AdminNotification,
    AuditLog,
    ContactMessage,
    CrmFollowup,
    CustomerNotification,
    InvestmentRecord,
    NewsletterSubscriber,
    StoreSettings,
)
from app.models.order import (
    Address,
    Cart,
    CartItem,
    Coupon,
    CouponRedemption,
    CustomerPaymentPreference,
    InventoryReservation,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
)
from app.models.product import (
    Category,
    Inventory,
    InventoryTransaction,
    Product,
    ProductImage,
    ProductVideo,
    Review,
    WishlistItem,
)
from app.models.user import (
    AdminUser,
    CustomerProfile,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    User,
    UserSession,
)

__all__ = [
    "User",
    "CustomerProfile",
    "Role",
    "Permission",
    "RolePermission",
    "AdminUser",
    "UserSession",
    "PasswordResetToken",
    "Category",
    "Product",
    "ProductImage",
    "ProductVideo",
    "Inventory",
    "InventoryTransaction",
    "Review",
    "WishlistItem",
    "Address",
    "Cart",
    "CartItem",
    "Order",
    "OrderItem",
    "Payment",
    "OrderStatusHistory",
    "InventoryReservation",
    "Coupon",
    "CouponRedemption",
    "CustomerPaymentPreference",
    "AuditLog",
    "ContactMessage",
    "NewsletterSubscriber",
    "StoreSettings",
    "AdminNotification",
    "CustomerNotification",
    "CrmFollowup",
    "InvestmentRecord",
    "HomeBanner",
    "BackupRun",
    "TickerItem",
    "HomeVideo",
    "IngredientEntry",
    "StorySection",
    "FestivalTheme",
    "CustomPage",
    "SpinWheelConfig",
    "SpinWheelSlice",
    "SpinWheelEntry",
]
