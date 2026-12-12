"""Idempotent database seed script for RBAC roles, store settings, and initial 5 sample SKUs."""

from decimal import Decimal
from typing import Dict, List, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import session_scope
from app.core.security import hash_lookup_key, hash_password, validate_password_strength
from app.models.operations import StoreSettings
from app.models.product import (
    Category,
    Inventory,
    InventoryTransaction,
    Product,
    ProductImage,
)
from app.models.user import AdminUser, Permission, Role, RolePermission, User

PERMISSIONS_CATALOG: List[Tuple[str, str]] = [
    ("products.read", "View all products and drafts in admin console"),
    ("products.write", "Create, edit, delete products and upload product images"),
    ("orders.read", "View customer orders and order details"),
    ("orders.update", "Update order fulfillment statuses and verify payments"),
    ("customers.read", "View customer profiles and order summaries"),
    ("customers.manage", "Activate or suspend customer accounts"),
    ("inventory.read", "View inventory stock levels and movement history"),
    ("inventory.adjust", "Perform manual inventory adjustments"),
    ("reports.read", "View sales analytics and export CSV/Excel reports"),
    ("settings.manage", "Edit store configuration and payment/shipping settings"),
    ("audit.read", "Inspect administrative audit logs"),
]

ROLE_DEFINITIONS: Dict[str, Tuple[str, List[str]]] = {
    "super_admin": (
        "Full system owner with access to all operations and settings",
        [code for code, _ in PERMISSIONS_CATALOG],
    ),
    "store_manager": (
        "Manages products, inventory, orders, customers, and reports",
        [
            "products.read",
            "products.write",
            "orders.read",
            "orders.update",
            "customers.read",
            "inventory.read",
            "inventory.adjust",
            "reports.read",
        ],
    ),
    "order_staff": (
        "Authorized staff for viewing inventory and fulfilling orders",
        [
            "products.read",
            "orders.read",
            "orders.update",
            "inventory.read",
        ],
    ),
}

INITIAL_PRODUCTS = [
    {
        "sku": "KO-SOAP-001",
        "name": "Coconut Radiance",
        "slug": "coconut-radiance",
        "short_description": "Handmade bathing bar for skin brightening (100g). Sample INR price placeholder — confirm in Admin Console.",
        "description": (
            "Crafted with coconut, palm, castor and safflower oils, plus virgin coconut oil and kaolin clay. "
            "This gentle bar helps cleanse the skin, support softness, reduce moisture loss and create a rich, creamy lather."
        ),
        "price_inr": Decimal("199.00"),
        "weight_grams": 100,
        "ingredients": "Coconut oil, palm oil, castor oil, safflower oil, virgin coconut oil, kaolin clay",
        "benefits": (
            "Helps cleanse the skin, support softness, reduce moisture loss, and create a rich, creamy lather. "
            "Labelled for skin brightening cleansing rituals. (Sample INR price placeholder pending confirmation.)"
        ),
        "usage_instructions": "Lather gently onto wet skin with water and rinse thoroughly.",
        "storage_instructions": "Store in a cool, dry place on a well-drained soap dish away from standing water.",
        "image_path": "/images/products/coconut-radiance.jpg",
        "is_featured": True,
        "is_bestseller": True,
        "stock": 25,
    },
    {
        "sku": "KO-SOAP-002",
        "name": "Lemon Fresh",
        "slug": "lemon-fresh",
        "short_description": "Handmade bathing bar for acne skin (100g). Sample INR price placeholder — confirm in Admin Console.",
        "description": (
            "Made with lemon zest, bentonite clay and Brazilian yellow clay, together with our nourishing base oils. "
            "It helps absorb excess surface oil, lift away impurities and gently exfoliate for smoother-feeling skin."
        ),
        "price_inr": Decimal("189.00"),
        "weight_grams": 100,
        "ingredients": "Lemon zest, bentonite clay, Brazilian yellow clay, nourishing base oils",
        "benefits": (
            "Helps absorb excess surface oil, lift away impurities, and gently exfoliate for smoother-feeling skin. "
            "Labelled for acne-prone skin care. (Sample INR price placeholder pending confirmation.)"
        ),
        "usage_instructions": "Lather gently onto wet skin with water and rinse thoroughly.",
        "storage_instructions": "Store in a cool, dry place on a well-drained soap dish away from standing water.",
        "image_path": "/images/products/lemon-fresh.jpg",
        "is_featured": True,
        "is_bestseller": False,
        "stock": 25,
    },
    {
        "sku": "KO-SOAP-003",
        "name": "Marine Green",
        "slug": "marine-green",
        "short_description": "Handmade bathing bar for oily and combination skin (100g). Full ingredients & INR price pending.",
        "description": (
            "Handmade 100g bathing bar for oily and combination skin by Karnatik Organic Cosmetics. "
            "[Placeholder Notice — Replace with verified formulation story in /admin/products before publishing final copy.]"
        ),
        "price_inr": Decimal("209.00"),
        "weight_grams": 100,
        "ingredients": "[Sample Placeholder — Enter verified ingredients in Admin Console before publishing.]",
        "benefits": (
            "Formulated for oily and combination skin cleansing rituals. "
            "[Sample Placeholder — Enter verified cosmetic benefits in Admin Console; avoid unverified medical claims.]"
        ),
        "usage_instructions": "Lather gently onto wet skin with water and rinse thoroughly.",
        "storage_instructions": "Store in a cool, dry place on a well-drained soap dish away from standing water.",
        "image_path": "/images/products/marine-green.jpg",
        "is_featured": True,
        "is_bestseller": True,
        "stock": 20,
    },
    {
        "sku": "KO-SOAP-004",
        "name": "French Rose",
        "slug": "french-rose",
        "short_description": "Handmade bathing bar for dry skin (100g). Full ingredients & INR price pending.",
        "description": (
            "Handmade 100g bathing bar for dry skin by Karnatik Organic Cosmetics. "
            "[Placeholder Notice — Replace with verified formulation story in /admin/products before publishing final copy.]"
        ),
        "price_inr": Decimal("219.00"),
        "weight_grams": 100,
        "ingredients": "[Sample Placeholder — Enter verified ingredients in Admin Console before publishing.]",
        "benefits": (
            "Formulated for dry skin cleansing rituals. "
            "[Sample Placeholder — Enter verified cosmetic benefits in Admin Console; avoid unverified medical claims.]"
        ),
        "usage_instructions": "Lather gently onto wet skin with water and rinse thoroughly.",
        "storage_instructions": "Store in a cool, dry place on a well-drained soap dish away from standing water.",
        "image_path": "/images/products/french-rose.jpg",
        "is_featured": True,
        "is_bestseller": True,
        "stock": 20,
    },
    {
        "sku": "KO-SOAP-005",
        "name": "Lavender Meadow",
        "slug": "lavender-meadow",
        "short_description": "Handmade bathing bar for dull skin (100g). Sample INR price placeholder — confirm in Admin Console.",
        "description": (
            "Infused with lavender, rice water and Brazilian purple clay, this botanical bar helps absorb surface oil "
            "and refine the feel of the skin. Its calming ingredients turn everyday cleansing into a gentle ritual."
        ),
        "price_inr": Decimal("219.00"),
        "weight_grams": 100,
        "ingredients": "Lavender, rice water, Brazilian purple clay",
        "benefits": (
            "Helps absorb surface oil, refine the feel of the skin, and turn everyday cleansing into a gentle ritual. "
            "Labelled for dull skin care. (Sample INR price placeholder pending confirmation.)"
        ),
        "usage_instructions": "Lather gently onto wet skin with water and rinse thoroughly.",
        "storage_instructions": "Store in a cool, dry place on a well-drained soap dish away from standing water.",
        "image_path": "/images/products/lavender-meadow.jpg",
        "is_featured": True,
        "is_bestseller": False,
        "stock": 18,
    },
]


def seed_database(db: Session, *, create_bootstrap_admin: bool = True) -> None:
    """Populate RBAC roles/permissions, default store settings, categories, and 5 sample SKUs."""
    # 1. Permissions
    perm_map: Dict[str, Permission] = {}
    existing_perms = {p.code: p for p in db.execute(select(Permission)).scalars().all()}
    for code, desc in PERMISSIONS_CATALOG:
        perm = existing_perms.get(code)
        if not perm:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    # 2. Roles & RolePermissions
    existing_roles = {r.name: r for r in db.execute(select(Role)).scalars().all()}
    role_map: Dict[str, Role] = {}
    for role_name, (desc, perm_codes) in ROLE_DEFINITIONS.items():
        role = existing_roles.get(role_name)
        if not role:
            role = Role(name=role_name, description=desc)
            db.add(role)
            db.flush()
        role_map[role_name] = role

        current_links = {
            rp.permission_id
            for rp in db.execute(
                select(RolePermission).where(RolePermission.role_id == role.id)
            ).scalars()
        }
        for code in perm_codes:
            p = perm_map[code]
            if p.id not in current_links:
                db.add(RolePermission(role_id=role.id, permission_id=p.id))

    # 3. Singleton StoreSettings
    store_settings = db.execute(select(StoreSettings).where(StoreSettings.id == 1)).scalar_one_or_none()
    verified_addr = (
        "118/119, Manohar Layout, Abbalagere 1st Hobli, "
        "Basavana Ganguru, Shivamogga, Karnataka 577204, India"
    )
    if not store_settings:
        db.add(
            StoreSettings(
                id=1,
                business_email="Karnatikorganics@gmail.com",
                business_phone="+91-7899898719",
                whatsapp_number="+91-7899898719",
                business_address=verified_addr,
            )
        )
    elif (
        not store_settings.business_email
        and not store_settings.business_phone
        and store_settings.business_address in ("", "Karnataka, India")
    ):
        store_settings.business_email = "Karnatikorganics@gmail.com"
        store_settings.business_phone = "+91-7899898719"
        store_settings.whatsapp_number = "+91-7899898719"
        store_settings.business_address = verified_addr

    # 4. Default Category
    category = db.execute(select(Category).where(Category.slug == "handmade-soaps")).scalar_one_or_none()
    if not category:
        category = Category(
            name="Handmade Soaps",
            slug="handmade-soaps",
            description="Small-batch handmade bathing bars crafted in Karnataka.",
            is_active=True,
        )
        db.add(category)
        db.flush()

    # 5. Initial 5 Products
    for item in INITIAL_PRODUCTS:
        existing_product = db.execute(
            select(Product).where(Product.slug == item["slug"])
        ).scalar_one_or_none()
        if existing_product:
            existing_imgs = db.execute(
                select(ProductImage).where(ProductImage.product_id == existing_product.id)
            ).scalars().all()
            for img in existing_imgs:
                if img.file_path.startswith("/placeholders/"):
                    img.file_path = item["image_path"]
                    img.alt_text = f"Karnatik Organic Cosmetics — {item['name']} Soap ({item['weight_grams']}g)"
            if existing_product.is_placeholder_data and (
                "[SAMPLE PLACEHOLDER" in (existing_product.description or "")
                or "[Sample Placeholder]" in (existing_product.short_description or "")
            ):
                existing_product.short_description = item["short_description"]
                existing_product.description = item["description"]
                existing_product.ingredients = item["ingredients"]
                existing_product.benefits = item["benefits"]
                existing_product.weight_grams = item["weight_grams"]
            continue

        product = Product(
            category_id=category.id,
            sku=item["sku"],
            name=item["name"],
            slug=item["slug"],
            short_description=item["short_description"],
            description=item["description"],
            price_inr=item["price_inr"],
            weight_grams=item["weight_grams"],
            ingredients=item["ingredients"],
            benefits=item["benefits"],
            usage_instructions=item["usage_instructions"],
            storage_instructions=item["storage_instructions"],
            is_featured=item["is_featured"],
            is_bestseller=item["is_bestseller"],
            is_active=True,
            is_placeholder_data=True,
        )
        db.add(product)
        db.flush()

        db.add(
            ProductImage(
                product_id=product.id,
                file_path=item["image_path"],
                alt_text=f"Karnatik Organic Cosmetics — {item['name']} Soap ({item['weight_grams']}g)",
                display_order=0,
                is_primary=True,
            )
        )
        db.add(
            Inventory(
                product_id=product.id,
                available_quantity=item["stock"],
                low_stock_threshold=5,
            )
        )
        db.add(
            InventoryTransaction(
                product_id=product.id,
                quantity_delta=item["stock"],
                quantity_after=item["stock"],
                reason="initial_seed",
                note="Initial catalogue placeholder stock",
            )
        )

    # 6. Optional initial super_admin bootstrap ONLY if no admin exists yet & password provided
    if create_bootstrap_admin:
        any_admin = db.execute(select(AdminUser.id)).first()
        app_settings = get_settings()
        if not any_admin and app_settings.bootstrap_admin_password:
            email = app_settings.bootstrap_admin_email.strip().lower()
            pwd = app_settings.bootstrap_admin_password
            pw_err = validate_password_strength(pwd, email=email)
            if pw_err:
                raise ValueError(f"BOOTSTRAP_ADMIN_PASSWORD rejected: {pw_err}")
            email_digest = hash_lookup_key(email, purpose="email")
            existing_user = db.execute(select(User).where(User.email_hash == email_digest)).scalar_one_or_none()
            if not existing_user:
                user = User(
                    email=email,
                    email_hash=email_digest,
                    password_hash=hash_password(pwd),
                    user_type="admin",
                    is_active=True,
                )
                db.add(user)
                db.flush()
                db.add(
                    AdminUser(
                        user_id=user.id,
                        role_id=role_map["super_admin"].id,
                        display_name=app_settings.bootstrap_admin_name,
                    )
                )


if __name__ == "__main__":
    with session_scope() as session:
        seed_database(session, create_bootstrap_admin=True)
        print("Seed completed successfully.")
