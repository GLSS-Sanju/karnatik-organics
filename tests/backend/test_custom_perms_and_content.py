"""Tests for per-admin custom tab permissions, super-admin-only colors, and Ingredients/Our Story CRUD."""

from app.main import create_app
from tests.backend.conftest import get_new_client


def _login(app, email: str, password: str):
    tc = get_new_client(app)
    res = tc.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return tc


def test_ganesh_custom_permissions_add_and_remove_live(test_env):
    app = create_app()
    super_adm = _login(app, "owner@karnatik.test", "KarnatikBoss!2026")

    # 1. Super Admin creates Ganesh with ONLY Orders, Products, and Inventory
    created = super_adm.post(
        "/api/v1/admin/users",
        json={
            "display_name": "Ganesh",
            "username": "ganesh_ops",
            "email": "ganesh@karnatikorganics.in",
            "password": "KarnatikOps!2026",
            "role_name": "store_manager",
            "custom_permissions": [
                "orders.read",
                "orders.update",
                "products.read",
                "products.write",
                "inventory.read",
                "inventory.adjust",
            ],
        },
    )
    assert created.status_code == 201, created.text
    ganesh_id = created.json()["id"]

    # 2. Ganesh logs in via unified /api/v1/auth/login
    ganesh = _login(app, "ganesh_ops", "KarnatikOps!2026")
    assert ganesh.get("/api/v1/admin/orders").status_code == 200
    assert ganesh.get("/api/v1/admin/products").status_code == 200
    assert ganesh.get("/api/v1/admin/inventory").status_code == 200
    # Blocked from unchecked tabs
    assert ganesh.get("/api/v1/admin/coupons").status_code == 403
    assert ganesh.get("/api/v1/admin/ingredients").status_code == 403
    assert ganesh.get("/api/v1/admin/settings").status_code == 403

    # 3. Super Admin updates Ganesh: ADD Coupons & Offers, REMOVE Orders
    upd = super_adm.patch(
        f"/api/v1/admin/users/{ganesh_id}",
        json={
            "custom_permissions": [
                "products.read",
                "products.write",
                "inventory.read",
                "inventory.adjust",
                "coupons.manage",
            ],
        },
    )
    assert upd.status_code == 200, upd.text

    # 4. Immediate enforcement on Ganesh's EXISTING session (no relogin needed!)
    assert ganesh.get("/api/v1/admin/coupons").status_code == 200
    assert ganesh.get("/api/v1/admin/orders").status_code == 403
    assert ganesh.get("/api/v1/admin/products").status_code == 200


def test_branding_colors_locked_to_super_admin_only(test_env):
    app = create_app()
    super_adm = _login(app, "owner@karnatik.test", "KarnatikBoss!2026")

    # Non-super-admin explicitly granted settings.manage STILL cannot change theme colours
    created = super_adm.post(
        "/api/v1/admin/users",
        json={
            "display_name": "Settings Helper",
            "username": "settings_mgr",
            "email": "helper@karnatikorganics.in",
            "password": "DeskSecure!2026",
            "role_name": "store_manager",
            "custom_permissions": ["settings.manage"],
        },
    )
    assert created.status_code == 201
    helper = _login(app, "settings_mgr", "DeskSecure!2026")

    denied = helper.patch(
        "/api/v1/admin/settings",
        json={"brand_primary_hex": "#112233"},
    )
    assert denied.status_code == 403

    denied_logo = helper.delete("/api/v1/admin/settings/branding/logo")
    assert denied_logo.status_code == 403

    # Super Admin CAN change theme colours
    ok = super_adm.patch(
        "/api/v1/admin/settings",
        json={"brand_primary_hex": "#8B1E1C", "brand_hover_hex": "#6E1614"},
    )
    assert ok.status_code == 200
    assert ok.json()["brand_primary_hex"] == "#8B1E1C"


def test_ingredients_crud_and_our_story_with_content_permission(test_env):
    app = create_app()
    super_adm = _login(app, "owner@karnatik.test", "KarnatikBoss!2026")

    # Create content-only editor
    created = super_adm.post(
        "/api/v1/admin/users",
        json={
            "display_name": "Story Editor",
            "username": "story_editor",
            "email": "story@karnatikorganics.in",
            "password": "BrandNotes!2026",
            "role_name": "store_manager",
            "custom_permissions": ["content.manage"],
        },
    )
    assert created.status_code == 201
    editor = _login(app, "story_editor", "BrandNotes!2026")

    # Create ingredient
    c_res = editor.post(
        "/api/v1/admin/ingredients",
        json={
            "title": "Virgin Coconut Oil",
            "subtitle": "Cold-pressed • Karnataka",
            "description": "Rich natural emollient for gentle daily cleansing.",
            "benefits": "Supports softness and creamy lather.",
            "display_order": 1,
            "is_active": True,
        },
    )
    assert c_res.status_code == 201, c_res.text
    ing_id = c_res.json()["id"]

    # Visible publicly
    pub = get_new_client(app).get("/api/v1/public/ingredients")
    assert pub.status_code == 200
    assert any(row["title"] == "Virgin Coconut Oil" for row in pub.json())

    # Update ingredient
    u_res = editor.patch(
        f"/api/v1/admin/ingredients/{ing_id}",
        json={
            "title": "Cold-Pressed Virgin Coconut Oil",
            "subtitle": "Shivamogga Farms",
            "description": "Updated verified sourcing description.",
            "benefits": "Deep hydration.",
            "display_order": 0,
            "is_active": True,
        },
    )
    assert u_res.status_code == 200
    assert u_res.json()["title"] == "Cold-Pressed Virgin Coconut Oil"

    # Update Our Story
    s_res = editor.patch(
        "/api/v1/admin/our-story",
        json={
            "our_story_heading": "Our Handmade Journey",
            "our_story_body": "Small batch crafted in Shivamogga.",
            "our_story_mission": "Honest ingredients.",
            "our_story_vision": "Pure daily skincare.",
        },
    )
    assert s_res.status_code == 200
    store = get_new_client(app).get("/api/v1/public/store-info").json()
    assert store["our_story_heading"] == "Our Handmade Journey"

    # Delete ingredient
    d_res = editor.delete(f"/api/v1/admin/ingredients/{ing_id}")
    assert d_res.status_code == 200
    assert all(row["id"] != ing_id for row in get_new_client(app).get("/api/v1/public/ingredients").json())


def test_edit_old_product_ingredients_prefilled_story_and_story_sections_crud(test_env):
    app = create_app()
    adm = _login(app, "owner@karnatik.test", "KarnatikBoss!2026")

    # 1. Pre-filled default Our Story when DB fields are empty
    story = adm.get("/api/v1/admin/our-story").json()
    assert story["our_story_heading"] == "Made slowly. Chosen thoughtfully."
    assert "Coconut Radiance" in story["our_story_body"]

    # 2. Edit existing (old) product ingredients
    prods = adm.get("/api/v1/admin/content/product-ingredients").json()
    assert len(prods) >= 1
    target = prods[0]
    upd = adm.patch(
        f"/api/v1/admin/content/product-ingredients/{target['id']}",
        json={
            "ingredients": "Verified organic oils and mineral clay.",
            "benefits": "Gentle everyday cleansing.",
            "weight_grams": 110,
            "is_placeholder_data": False,
        },
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["ingredients"] == "Verified organic oils and mineral clay."
    assert upd.json()["weight_grams"] == 110

    # 3. Story Sections CRUD (add new, list publicly, edit, delete)
    sc = adm.post(
        "/api/v1/admin/story-sections",
        json={
            "title": "Our Farmers & Sourcing",
            "tag": "2026 Chapter",
            "body": "Sourced directly from growers across Karnataka.",
            "display_order": 1,
            "is_active": True,
        },
    )
    assert sc.status_code == 201, sc.text
    sec_id = sc.json()["id"]

    pub_secs = get_new_client(app).get("/api/v1/public/story-sections").json()
    assert any(s["id"] == sec_id and s["title"] == "Our Farmers & Sourcing" for s in pub_secs)

    su = adm.patch(
        f"/api/v1/admin/story-sections/{sec_id}",
        json={
            "title": "Our Shivamogga Farmers",
            "tag": "Updated",
            "body": "Direct partnerships with local cold-press mills.",
            "display_order": 0,
            "is_active": True,
        },
    )
    assert su.status_code == 200 and su.json()["title"] == "Our Shivamogga Farmers"

    sd = adm.delete(f"/api/v1/admin/story-sections/{sec_id}")
    assert sd.status_code == 200
    assert all(s["id"] != sec_id for s in get_new_client(app).get("/api/v1/public/story-sections").json())

