"""Main API v1 router aggregating public, customer, and isolated admin routes."""

from fastapi import APIRouter

from app.api.v1 import account, auth, cart, content, orders, payments, products, public, shipping, spin_wheel
from app.api.v1.admin import (
    auth as admin_auth,
    backups as admin_backups,
    customers as admin_customers,
    dashboard as admin_dashboard,
    festivals as admin_festivals,
    homepage as admin_homepage,
    inventory as admin_inventory,
    operations_crm as admin_operations_crm,
    orders as admin_orders,
    pages as admin_pages,
    products as admin_products,
    reports as admin_reports,
    settings as admin_settings,
    spin_wheel as admin_spin_wheel,
    super_ops as admin_super_ops,
    users as admin_users,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(public.router)
api_router.include_router(content.router)
api_router.include_router(auth.router)
api_router.include_router(products.router)
api_router.include_router(account.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(payments.router)
api_router.include_router(shipping.router)
api_router.include_router(spin_wheel.router)

api_router.include_router(admin_auth.router)
api_router.include_router(admin_backups.router)
api_router.include_router(admin_dashboard.router)
api_router.include_router(admin_customers.router)
api_router.include_router(admin_products.router)
api_router.include_router(admin_inventory.router)
api_router.include_router(admin_orders.router)
api_router.include_router(admin_reports.router)
api_router.include_router(admin_settings.router)
api_router.include_router(admin_users.router)
api_router.include_router(admin_operations_crm.router)
api_router.include_router(admin_super_ops.router)
api_router.include_router(admin_homepage.router)
api_router.include_router(admin_festivals.router)
api_router.include_router(admin_pages.router)
api_router.include_router(admin_spin_wheel.router)
