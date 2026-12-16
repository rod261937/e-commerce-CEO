"""Automatic database initialization and sample-data seeding.

On application startup this module:
  1. Creates all SQLAlchemy tables (idempotent).
  2. Seeds roles, permissions, and default development users if they don't exist.
  3. Seeds dimensional data (from database/seed.sql) if dim tables are empty.
  4. Seeds development business data (customers, products, suppliers, etc.)

Never overwrites existing user passwords or business records.
"""

import os
import random
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from .database import engine, SessionLocal, Base
from . import models  # noqa: F401  (ensures models are registered on Base)
from .auth import hash_password

# Resolve paths relative to this file.
_APP_DIR = Path(__file__).resolve().parents[0]
_BACKEND_DIR = _APP_DIR.parents[0]
_PROJECT_ROOT = _BACKEND_DIR.parents[0]
_DATABASE_DIR = _PROJECT_ROOT / "database"

SEED_FILE = _DATABASE_DIR / "seed.sql"

# ---------------------------------------------------------------------------
# Role and permission definitions
# ---------------------------------------------------------------------------
ROLE_DEFINITIONS = [
    {
        "name": "super_admin",
        "display_name": "Super Admin",
        "description": "Full system access",
        "is_system": True,
        "permissions": ["*"],  # all permissions
    },
    {
        "name": "ceo",
        "display_name": "CEO",
        "description": "Executive dashboard and reports",
        "is_system": True,
        "permissions": [
            "dashboard:read", "analytics:read", "reports:read",
            "users:read", "orders:read", "products:read",
            "customers:read", "expenses:read", "refunds:read",
            "system:settings:read",
        ],
    },
    {
        "name": "finance_manager",
        "display_name": "Finance Manager",
        "description": "Payments, refunds, expenses, financial reports",
        "is_system": True,
        "permissions": [
            "payments:read", "payments:create", "refunds:read", "refunds:create", "refunds:approve",
            "expenses:read", "expenses:create", "expenses:approve",
            "dashboard:read", "analytics:read", "reports:read",
            "orders:read", "customers:read",
        ],
    },
    {
        "name": "sales_manager",
        "display_name": "Sales Manager",
        "description": "Sales orders, customers, products, sales reports",
        "is_system": True,
        "permissions": [
            "orders:read", "orders:create", "orders:update",
            "customers:read", "customers:create", "customers:update",
            "products:read", "products:create", "products:update",
            "dashboard:read", "analytics:read", "reports:read",
        ],
    },
    {
        "name": "inventory_manager",
        "display_name": "Inventory Manager",
        "description": "Products, categories, inventory, suppliers, purchase orders",
        "is_system": True,
        "permissions": [
            "products:read", "products:create", "products:update",
            "categories:read", "categories:create", "categories:update",
            "inventory:read", "inventory:update",
            "suppliers:read", "suppliers:create", "suppliers:update",
            "purchase_orders:read", "purchase_orders:create",
            "purchase_orders:approve", "purchase_orders:receive",
            "dashboard:read",
        ],
    },
    {
        "name": "customer_service",
        "display_name": "Customer Service",
        "description": "Customer records, order history, support",
        "is_system": True,
        "permissions": [
            "customers:read", "customers:update",
            "orders:read",
            "refunds:read", "refunds:create",
            "dashboard:read",
        ],
    },
]

PERMISSION_DEFINITIONS = [
    # Users
    ("users:create", "Create Users", "users", "create", "Create new user accounts"),
    ("users:read", "Read Users", "users", "read", "View user accounts"),
    ("users:update", "Update Users", "users", "update", "Modify user accounts"),
    ("users:delete", "Delete Users", "users", "delete", "Delete user accounts"),
    ("users:manage_roles", "Manage Roles", "users", "manage_roles", "Create and modify roles"),
    # Products
    ("products:create", "Create Products", "products", "create", "Create new products"),
    ("products:read", "Read Products", "products", "read", "View products"),
    ("products:update", "Update Products", "products", "update", "Modify products"),
    ("products:delete", "Delete Products", "products", "delete", "Delete products"),
    # Categories
    ("categories:create", "Create Categories", "categories", "create", "Create categories"),
    ("categories:read", "Read Categories", "categories", "read", "View categories"),
    ("categories:update", "Update Categories", "categories", "update", "Modify categories"),
    ("categories:delete", "Delete Categories", "categories", "delete", "Delete categories"),
    # Suppliers
    ("suppliers:create", "Create Suppliers", "suppliers", "create", "Create suppliers"),
    ("suppliers:read", "Read Suppliers", "suppliers", "read", "View suppliers"),
    ("suppliers:update", "Update Suppliers", "suppliers", "update", "Modify suppliers"),
    ("suppliers:delete", "Delete Suppliers", "suppliers", "delete", "Delete suppliers"),
    # Inventory
    ("inventory:read", "Read Inventory", "inventory", "read", "View inventory"),
    ("inventory:update", "Update Inventory", "inventory", "update", "Adjust inventory"),
    # Purchase Orders
    ("purchase_orders:create", "Create Purchase Orders", "purchase_orders", "create", "Create POs"),
    ("purchase_orders:read", "Read Purchase Orders", "purchase_orders", "read", "View POs"),
    ("purchase_orders:approve", "Approve Purchase Orders", "purchase_orders", "approve", "Approve POs"),
    ("purchase_orders:receive", "Receive Purchase Orders", "purchase_orders", "receive", "Receive PO goods"),
    ("purchase_orders:delete", "Delete Purchase Orders", "purchase_orders", "delete", "Delete POs"),
    # Orders
    ("orders:create", "Create Orders", "orders", "create", "Create sales orders"),
    ("orders:read", "Read Orders", "orders", "read", "View orders"),
    ("orders:update", "Update Orders", "orders", "update", "Modify orders"),
    ("orders:delete", "Delete Orders", "orders", "delete", "Delete orders"),
    # Payments & Refunds
    ("payments:create", "Create Payments", "payments", "create", "Record payments"),
    ("payments:read", "Read Payments", "payments", "read", "View payments"),
    ("refunds:create", "Create Refunds", "refunds", "create", "Create refunds"),
    ("refunds:read", "Read Refunds", "refunds", "read", "View refunds"),
    ("refunds:approve", "Approve Refunds", "refunds", "approve", "Approve refunds"),
    # Expenses
    ("expenses:create", "Create Expenses", "expenses", "create", "Record expenses"),
    ("expenses:read", "Read Expenses", "expenses", "read", "View expenses"),
    ("expenses:approve", "Approve Expenses", "expenses", "approve", "Approve expenses"),
    # Customers
    ("customers:create", "Create Customers", "customers", "create", "Create customers"),
    ("customers:read", "Read Customers", "customers", "read", "View customers"),
    ("customers:update", "Update Customers", "customers", "update", "Modify customers"),
    ("customers:delete", "Delete Customers", "customers", "delete", "Delete customers"),
    # Dashboard & Analytics
    ("dashboard:read", "Read Dashboard", "dashboard", "read", "View CEO dashboard"),
    ("analytics:read", "Read Analytics", "analytics", "read", "View analytics reports"),
    ("reports:read", "Read Reports", "reports", "read", "View and export reports"),
    # System
    ("system:settings:read", "Read System Settings", "system", "settings:read", "View system settings"),
    ("system:audit_logs:read", "Read Audit Logs", "system", "audit_logs:read", "View audit logs"),
    ("system:notifications:create", "Create Notifications", "system", "notifications:create", "Send notifications"),
    ("system:approvals:all", "Manage All Approvals", "system", "approvals:all", "View all approvals"),
]


def _read_sql_file(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def init_db() -> None:
    """Create all tables and seed initial data if tables are empty."""
    # 1. Create all tables (idempotent)
    Base.metadata.create_all(bind=engine)

    db: Session = SessionLocal()
    try:
        # 2. Seed roles and permissions (only if empty)
        if db.query(models.Role).count() == 0:
            _seed_roles_and_permissions(db)

        # 3. Seed default development users (only if they don't exist)
        _seed_default_users(db)

        # 4. Seed dimensional data from seed.sql if dim tables are empty
        if db.query(models.DimDepartment).count() == 0 and SEED_FILE.exists():
            _execute_seed_sql(db)

        # 5. Seed development business data if tables are empty
        if db.query(models.Customer).count() == 0:
            _seed_development_data(db)

        # 6. Fill any still-empty ERP modules with DEMO records (idempotent)
        seed_demo_extras(db)

        db.commit()
    except Exception as exc:
        db.rollback()
        raise
    finally:
        db.close()


def _seed_roles_and_permissions(db: Session) -> None:
    """Create permissions and roles with their permissions."""
    # Create permissions
    perm_objs = {}
    for name, display_name, resource, action, description in PERMISSION_DEFINITIONS:
        perm = models.Permission(
            name=name,
            display_name=display_name,
            resource=resource,
            action=action,
            description=description,
        )
        db.add(perm)
        db.flush()
        perm_objs[name] = perm

    # Create roles
    for role_def in ROLE_DEFINITIONS:
        role = models.Role(
            name=role_def["name"],
            display_name=role_def["display_name"],
            description=role_def["description"],
            is_system=role_def["is_system"],
        )
        db.add(role)
        db.flush()

        if "*" in role_def["permissions"]:
            # Super admin gets all permissions
            for perm in perm_objs.values():
                db.add(models.RolePermission(role_id=role.id, permission_id=perm.id))
        else:
            for perm_name in role_def["permissions"]:
                perm = perm_objs.get(perm_name)
                if perm:
                    db.add(models.RolePermission(role_id=role.id, permission_id=perm.id))


def _seed_default_users(db: Session) -> None:
    """Create default development accounts if they don't exist."""
    import os as _os

    super_admin_role = db.query(models.Role).filter(models.Role.name == "super_admin").first()
    ceo_role = db.query(models.Role).filter(models.Role.name == "ceo").first()
    finance_role = db.query(models.Role).filter(models.Role.name == "finance_manager").first()
    sales_role = db.query(models.Role).filter(models.Role.name == "sales_manager").first()
    inventory_role = db.query(models.Role).filter(models.Role.name == "inventory_manager").first()
    support_role = db.query(models.Role).filter(models.Role.name == "customer_service").first()

    def _ensure_user(email, username, full_name, password, role, is_superuser=False):
        existing = db.query(models.User).filter(models.User.email == email).first()
        if existing:
            return existing
        user = models.User(
            username=username,
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            is_active=True,
            is_superuser=is_superuser,
        )
        db.add(user)
        db.flush()
        if role:
            db.add(models.UserRole(user_id=user.id, role_id=role.id))
        return user

    _ensure_user(
        _os.getenv("SUPERADMIN_EMAIL", "admin@example.com"),
        "admin",
        _os.getenv("SUPERADMIN_NAME", "System Administrator"),
        _os.getenv("SUPERADMIN_PASSWORD", "AdminPass123!"),
        super_admin_role,
        is_superuser=True,
    )
    _ensure_user(
        _os.getenv("CEO_EMAIL", "ceo@example.com"),
        "ceo",
        "Chief Executive Officer",
        _os.getenv("CEO_PASSWORD", "CeoPass123!"),
        ceo_role,
    )
    _ensure_user(
        _os.getenv("FINANCE_EMAIL", "finance@example.com"),
        "finance",
        "Finance Manager",
        _os.getenv("FINANCE_PASSWORD", "FinancePass123!"),
        finance_role,
    )
    _ensure_user(
        _os.getenv("SALES_EMAIL", "sales@example.com"),
        "sales",
        "Sales Manager",
        _os.getenv("SALES_PASSWORD", "SalesPass123!"),
        sales_role,
    )
    _ensure_user(
        _os.getenv("INVENTORY_EMAIL", "inventory@example.com"),
        "inventory",
        "Inventory Manager",
        _os.getenv("INVENTORY_PASSWORD", "InventoryPass123!"),
        inventory_role,
    )
    _ensure_user(
        _os.getenv("SUPPORT_EMAIL", "support@example.com"),
        "support",
        "Customer Service",
        _os.getenv("SUPPORT_PASSWORD", "SupportPass123!"),
        support_role,
    )


def _execute_seed_sql(db: Session) -> None:
    """Execute seed.sql against the database for dimensional data."""
    seed_sql = _read_sql_file(SEED_FILE)
    connection = db.connection()
    dbapi_connection = connection.connection
    dbapi_connection.executescript(seed_sql)


def _seed_development_data(db: Session) -> None:
    """Seed development business data: customers, products, suppliers, categories, departments."""
    from sqlalchemy import func

    # Only seed if tables are truly empty
    if db.query(models.Category).count() > 0:
        return

    random.seed(42)

    # Departments
    dept_names = ["Electronics", "Apparel", "Home & Living", "Groceries", "Sports & Outdoors"]
    departments = []
    for dname in dept_names:
        dep = models.Department(name=dname, description=f"{dname} department", status="active")
        db.add(dep)
        departments.append(dep)
    db.flush()

    # Categories
    category_names = [
        ("Mobile Phones", 0), ("Laptops & Computers", 0), ("Audio & Accessories", 0),
        ("Men's Wear", 1), ("Women's Wear", 1),
        ("Furniture", 2), ("Kitchenware", 2),
        ("Packaged Foods", 3), ("Fresh Produce", 3),
        ("Camping Gear", 4), ("Fitness Equipment", 4),
    ]
    categories = []
    for cname, dept_idx in category_names:
        cat = models.Category(name=cname, description=f"{cname} products", status="active")
        db.add(cat)
        categories.append(cat)
    db.flush()

    # Suppliers
    supplier_names = [
        ("SUP-001", "TechDistribute Inc.", "Alice Tan", "alice@techdistribute.com"),
        ("SUP-002", "FashionWholesale PH", "Bob Reyes", "bob@fashionwholesale.com"),
        ("SUP-003", "HomeGoods Supply", "Carmen Lim", "carmen@homegoods.com"),
        ("SUP-004", "Fresh Foods Distributor", "David Ong", "david@freshfoods.com"),
        ("SUP-005", "Sports Depot", "Eva Santos", "eva@sportsdepot.com"),
    ]
    suppliers = []
    for scode, sname, contact, semail in supplier_names:
        sup = models.Supplier(
            supplier_code=scode,
            company_name=sname,
            contact_person=contact,
            email=semail,
            phone=f"+63 9{random.randint(100000000,999999999)}",
            address=f"{random.randint(1,999)} Business Park, Makati City",
            status="active",
            credit_terms="Net 30",
            created_by=1,
        )
        db.add(sup)
        suppliers.append(sup)
    db.flush()

    # Products
    product_data = [
        ("P-1001", "Smartphone X1", 0, 12000.0, 18999.0, 50),
        ("P-1002", "Smartphone Y2", 0, 9500.0, 14999.0, 40),
        ("P-2001", "Gaming Laptop Pro", 1, 45000.0, 64999.0, 15),
        ("P-2002", "Office Laptop 14\"", 1, 22000.0, 32999.0, 25),
        ("P-3001", "Wireless Earbuds", 2, 1500.0, 3499.0, 100),
        ("P-3002", "Bluetooth Speaker", 2, 2200.0, 4999.0, 60),
        ("P-4001", "Men's Denim Jacket", 3, 1200.0, 2999.0, 80),
        ("P-4002", "Men's Polo Shirt", 3, 600.0, 1499.0, 120),
        ("P-5001", "Women's Summer Dress", 4, 1100.0, 2799.0, 70),
        ("P-5002", "Women's Blouse", 4, 700.0, 1699.0, 90),
        ("P-6001", "Sofa Set", 5, 15000.0, 29999.0, 10),
        ("P-6002", "Dining Table", 5, 8000.0, 16999.0, 15),
        ("P-7001", "Rice Cooker", 6, 1800.0, 3499.0, 45),
        ("P-7002", "Blender", 6, 1600.0, 2999.0, 40),
        ("P-8001", "Canned Goods Pack", 7, 150.0, 399.0, 200),
        ("P-8002", "Instant Noodles Case", 7, 400.0, 899.0, 150),
        ("P-9001", "Organic Bananas", 8, 60.0, 120.0, 500),
        ("P-9002", "Fresh Apples (kg)", 8, 90.0, 180.0, 300),
        ("P-A001", "Camping Tent 4-person", 9, 3500.0, 7999.0, 30),
        ("P-A002", "Sleeping Bag", 9, 900.0, 2499.0, 50),
        ("P-B001", "Treadmill", 10, 18000.0, 34999.0, 12),
        ("P-B002", "Dumbbell Set", 10, 2500.0, 5999.0, 25),
    ]
    products = []
    for sku, pname, cat_idx, cost, price, stock in product_data:
        cat = categories[cat_idx % len(categories)]
        dep = departments[cat_idx % len(departments)]
        prod = models.Product(
            sku=sku,
            name=pname,
            description=f"High-quality {pname}",
            category_id=cat.id,
            department_id=dep.id,
            unit_cost=cost,
            selling_price=price,
            current_stock=stock,
            min_stock_level=max(5, stock // 10),
            max_stock_level=stock * 3,
            reorder_point=max(10, stock // 5),
            reorder_quantity=stock,
            status="active",
            track_inventory=True,
            created_by=1,
        )
        db.add(prod)
        products.append(prod)
    db.flush()

    # Inventory records
    for prod in products:
        inv = models.Inventory(
            product_id=prod.id,
            quantity_on_hand=prod.current_stock,
            quantity_available=prod.current_stock,
        )
        db.add(inv)

    # Customers
    first_names = ["Maria", "Juan", "Ana", "Robert", "Sarah", "Mark", "Grace", "Kevin", "Lisa", "Paolo"]
    last_names = ["Santos", "Dela Cruz", "Reyes", "Lim", "Gonzalez", "Villanueva", "Tan", "Bautista", "Delgado", "Rivera"]
    cities = ["Manila", "Quezon City", "Cebu", "Davao", "Makati", "Pasig", "Taguig"]
    segments = ["Regular", "VIP", "Premium"]

    customers = []
    for i in range(30):
        fname = random.choice(first_names)
        lname = random.choice(last_names)
        cust = models.Customer(
            customer_code=f"C-{i+1:03d}",
            first_name=fname,
            last_name=lname,
            email=f"{fname.lower()}.{lname.lower().replace(' ', '')}{i + 1}@email.com",
            phone=f"+63 9{random.randint(100000000,999999999)}",
            status=random.choice(["active", "active", "active", "inactive"]),
            segment=random.choice(segments),
            total_spent=round(random.uniform(0, 50000), 2),
            total_orders=random.randint(0, 15),
            created_by=1,
        )
        db.add(cust)
        customers.append(cust)
    db.flush()

    # --- Sample ERP orders (confirmed/paid/delivered) with payments ---
    # Gives the CEO dashboard realistic activity on first run.
    admin_user = db.query(models.User).filter(models.User.email == "admin@example.com").first()
    actor_id = admin_user.id if admin_user else 1
    orders_created = 0
    for idx in range(18):
        cust = customers[idx % len(customers)]
        prod = products[idx % len(products)]
        qty = (idx % 3) + 1
        month = (idx % 12) + 1
        order_date = datetime(2026, month, min(28, (idx * 3) % 27 + 1), 10, 0, 0)
        status = ["confirmed", "paid", "delivered"][idx % 3]
        unit_price = float(prod.selling_price)
        subtotal = round(unit_price * qty, 2)
        tax = round(subtotal * 0.12, 2)
        shipping = 0.0 if subtotal >= 2000 else 100.0
        total = round(subtotal + tax + shipping, 2)

        ord_obj = models.ERPOrder(
            order_number=f"SO-2026{month:02d}-SEED{idx+1:03d}",
            customer_id=cust.id,
            user_id=actor_id,
            status=status,
            order_date=order_date,
            subtotal=subtotal,
            discount_amount=0.0,
            tax_amount=tax,
            shipping_amount=shipping,
            total_amount=total,
            currency="PHP",
            notes="Development sample order",
        )
        db.add(ord_obj)
        db.flush()

        item = models.ERPOrderItem(
            order_id=ord_obj.id,
            product_id=prod.id,
            quantity=qty,
            unit_price=unit_price,
            discount_amount=0.0,
            tax_amount=tax,
            line_total=round(subtotal + tax, 2),
        )
        db.add(item)

        # Inventory movement (sale)
        inv = db.query(models.Inventory).filter(models.Inventory.product_id == prod.id).first()
        if inv:
            before = inv.quantity_on_hand
            after = max(0, before - qty)
            inv.quantity_on_hand = after
            inv.quantity_available = after - inv.quantity_reserved
            inv.last_stock_out = order_date
            db.add(models.InventoryMovement(
                inventory_id=inv.id, product_id=prod.id, movement_type="sale",
                reference_type="order", reference_id=ord_obj.id,
                quantity_change=-qty, quantity_before=before, quantity_after=after,
                unit_cost=float(prod.unit_cost), total_cost=float(prod.unit_cost) * qty,
                notes=f"Sale order {ord_obj.order_number}", created_by=actor_id,
                movement_date=order_date,
            ))

        if status in ("paid", "delivered"):
            db.add(models.Payment(
                payment_number=f"PAY-2026{month:02d}-SEED{idx+1:03d}",
                order_id=ord_obj.id, customer_id=cust.id, user_id=actor_id,
                payment_date=order_date, amount=total, currency="PHP",
                payment_method=["credit_card", "gcash", "maya"][idx % 3],
                status="completed", notes="Development sample payment",
            ))
        orders_created += 1

    # A few expenses so P&L/profit charts are non-trivial
    exp_cat = models.ExpenseCategory(name="Rent", description="Office rent", status="active")
    db.add(exp_cat)
    db.flush()
    for idx, amt in enumerate([25000.0, 25000.0, 12000.0]):
        db.add(models.Expense(
            expense_number=f"EXP-2026-SEED{idx+1:03d}", category_id=exp_cat.id, user_id=actor_id,
            expense_date=datetime(2026, (idx % 12) + 1, 5, 9, 0, 0), amount=amt, currency="PHP",
            description="Development sample expense", vendor="Sample Vendor",
            status="paid", paid_date=datetime(2026, (idx % 12) + 1, 6, 9, 0, 0),
        ))

    print(f"Development data seeded successfully ({orders_created} sample ERP orders).")


# ===========================================================================
# DEMO EXTRAS - fills remaining empty modules with clearly-labeled sample
# records. Every block is guarded (runs only when its table is empty or a
# DEMO marker is absent), so it is safe to run on every startup and safe to
# run against a database that already contains real user-created records.
# All generated records carry "DEMO" in notes/descriptions/reference numbers.
# ===========================================================================

def _admin_actor_id(db):
    u = db.query(models.User).filter(models.User.email == "admin@example.com").first()
    return u.id if u else 1


def _adjust_inventory(db, product, target_qty, movement_type, notes, actor_id, when=None):
    inv = db.query(models.Inventory).filter(models.Inventory.product_id == product.id).first()
    if not inv:
        inv = models.Inventory(product_id=product.id, quantity_on_hand=0, quantity_available=0)
        db.add(inv)
        db.flush()
    before = inv.quantity_on_hand
    change = target_qty - before
    inv.quantity_on_hand = target_qty
    inv.quantity_available = target_qty - inv.quantity_reserved
    inv.updated_at = datetime.utcnow()
    if change > 0:
        inv.last_stock_in = when or datetime.utcnow()
    elif change < 0:
        inv.last_stock_out = when or datetime.utcnow()
    db.add(models.InventoryMovement(
        inventory_id=inv.id, product_id=product.id, movement_type=movement_type,
        reference_type="adjustment", quantity_change=change,
        quantity_before=before, quantity_after=target_qty,
        unit_cost=float(product.unit_cost or 0), total_cost=abs(change) * float(product.unit_cost or 0),
        notes=notes, created_by=actor_id, movement_date=when or datetime.utcnow(),
    ))


def seed_demo_extras(db: Session) -> None:
    """Idempotently populate empty ERP modules with DEMO sample records."""
    actor = _admin_actor_id(db)
    products = db.query(models.Product).all()
    customers = db.query(models.Customer).all()
    if not products or not customers:
        return  # base development data not seeded yet; nothing safe to do

    # --- Suppliers: ensure SUP-001..010 exist -------------------------------
    extra_suppliers = [
        ("SUP-006", "Metro Office Supplies", "Frank Yu", "frank@metrooffice.com"),
        ("SUP-007", "Island Fresh Trading", "Grace Co", "grace@islandfresh.com"),
        ("SUP-008", "Digital Parts Hub", "Henry Sy", "henry@digitalparts.com"),
        ("SUP-009", "Kids & Baby Essentials", "Irene Go", "irene@kidsbaby.com"),
        ("SUP-010", "Tools & Hardware Depot", "Jose Ramos", "jose@toolsdepot.com"),
    ]
    for code, name, contact, email in extra_suppliers:
        if not db.query(models.Supplier).filter(models.Supplier.supplier_code == code).first():
            db.add(models.Supplier(supplier_code=code, company_name=name, contact_person=contact,
                                   email=email, phone="+63 917 000 0000", status="active",
                                   credit_terms="Net 30", created_by=actor))
    db.flush()

    # --- Customer addresses --------------------------------------------------
    if db.query(models.CustomerAddress).count() == 0:
        for i, cust in enumerate(customers[:15]):
            db.add(models.CustomerAddress(
                customer_id=cust.id, address_type="billing",
                street=f"{100 + i} Demo Street", city="Manila", province="Metro Manila",
                postal_code="1000", country="Philippines", is_default=True))
            db.add(models.CustomerAddress(
                customer_id=cust.id, address_type="shipping",
                street=f"{200 + i} Demo Avenue", city="Quezon City", province="Metro Manila",
                postal_code="1100", country="Philippines", is_default=False))
        db.flush()

    # --- Purchase orders (draft / pending / approved / received) -------------
    if db.query(models.PurchaseOrder).count() == 0:
        suppliers = db.query(models.Supplier).all()
        plans = [
            ("draft", 0), ("pending_approval", 0), ("approved", 0),
            ("received", 1), ("received", 1), ("partially_received", 0),
        ]
        for idx, (status, received_full) in enumerate(plans):
            sup = suppliers[idx % len(suppliers)]
            prod = products[(idx * 3) % len(products)]
            qty = 20 + idx * 5
            po = models.PurchaseOrder(
                po_number=f"PO-DEMO-{idx+1:03d}", supplier_id=sup.id, status=status,
                order_date=datetime(2026, (idx % 12) + 1, 10, 9, 0, 0),
                notes="DEMO purchase order",
                approved_by=actor if status in ("approved", "received", "partially_received") else None,
                approved_at=datetime(2026, (idx % 12) + 1, 11, 9, 0, 0) if status in ("approved", "received", "partially_received") else None,
                received_date=datetime(2026, (idx % 12) + 1, 15, 9, 0, 0) if status == "received" else None,
                created_by=actor,
            )
            db.add(po)
            db.flush()
            unit_cost = float(prod.unit_cost or 100)
            item = models.PurchaseOrderItem(
                purchase_order_id=po.id, product_id=prod.id, quantity_ordered=qty,
                quantity_received=qty if received_full else (qty // 2 if status == "partially_received" else 0),
                unit_cost=unit_cost, line_total=round(unit_cost * qty, 2), notes="DEMO item")
            db.add(item)
            subtotal = round(unit_cost * qty, 2)
            po.subtotal = subtotal
            po.tax_amount = round(subtotal * 0.12, 2)
            po.shipping_amount = 100.0 if subtotal < 2000 else 0.0
            po.total_amount = round(subtotal + po.tax_amount + po.shipping_amount, 2)
            if item.quantity_received > 0:
                inv = db.query(models.Inventory).filter(models.Inventory.product_id == prod.id).first()
                if not inv:
                    inv = models.Inventory(product_id=prod.id, quantity_on_hand=0, quantity_available=0)
                    db.add(inv)
                    db.flush()
                before = inv.quantity_on_hand
                after = before + item.quantity_received
                inv.quantity_on_hand = after
                inv.quantity_available = after - inv.quantity_reserved
                inv.last_stock_in = po.received_date or datetime.utcnow()
                db.add(models.InventoryMovement(
                    inventory_id=inv.id, product_id=prod.id, movement_type="purchase_receive",
                    reference_type="purchase_order", reference_id=po.id,
                    quantity_change=item.quantity_received, quantity_before=before, quantity_after=after,
                    unit_cost=unit_cost, total_cost=round(unit_cost * item.quantity_received, 2),
                    notes=f"DEMO receive against {po.po_number}", created_by=actor,
                    movement_date=po.received_date or datetime.utcnow()))
        db.flush()

    # --- Expenses: more categories + records across months -------------------
    if not db.query(models.ExpenseCategory).filter(models.ExpenseCategory.name == "Utilities").first():
        for name, desc in [("Utilities", "DEMO utilities"), ("Marketing", "DEMO marketing"),
                           ("Payroll", "DEMO payroll"), ("Maintenance", "DEMO maintenance")]:
            db.add(models.ExpenseCategory(name=name, description=desc, status="active"))
        db.flush()
    if not db.query(models.Expense).filter(models.Expense.expense_number.like("EXP-DEMO-%")).first():
        cats = {c.name: c for c in db.query(models.ExpenseCategory).all()}
        exp_plans = [
            ("Utilities", 8500.0, "paid"), ("Marketing", 15000.0, "paid"),
            ("Payroll", 48000.0, "paid"), ("Maintenance", 6200.0, "approved"),
            ("Utilities", 9200.0, "pending"), ("Marketing", 21000.0, "paid"),
            ("Payroll", 48500.0, "pending"), ("Maintenance", 4400.0, "paid"),
            ("Utilities", 7800.0, "paid"),
        ]
        approver = db.query(models.User).filter(models.User.email == "finance@example.com").first()
        for idx, (cat_name, amount, status) in enumerate(exp_plans):
            cat = cats.get(cat_name)
            if not cat:
                continue
            db.add(models.Expense(
                expense_number=f"EXP-DEMO-{idx+1:03d}", category_id=cat.id, user_id=actor,
                expense_date=datetime(2026, (idx % 12) + 1, 7, 9, 0, 0), amount=amount, currency="PHP",
                description=f"DEMO expense - {cat_name}", vendor="DEMO Vendor",
                status=status,
                approved_by=(approver.id if approver and status in ("paid", "approved") else None),
                approved_at=datetime(2026, (idx % 12) + 1, 8, 9, 0, 0) if status in ("paid", "approved") else None,
                paid_date=datetime(2026, (idx % 12) + 1, 9, 9, 0, 0) if status == "paid" else None,
            ))
        db.flush()

    # --- ERP Refunds tied to paid/delivered orders ----------------------------
    if db.query(models.Refund).count() == 0:
        paid_orders = db.query(models.ERPOrder).filter(
            models.ERPOrder.status.in_(("paid", "delivered"))).all()
        finance_user = db.query(models.User).filter(models.User.email == "finance@example.com").first()
        refunds_plan = [("approved", 1500.0, "DEMO refund - defective item"),
                        ("approved", 2500.0, "DEMO refund - wrong item shipped"),
                        ("pending", 999.0, "DEMO refund - awaiting review")]
        for idx, (rstatus, amount, reason) in enumerate(refunds_plan):
            if idx >= len(paid_orders):
                break
            order = paid_orders[idx]
            paid_total = sum(p.amount for p in db.query(models.Payment).filter(
                models.Payment.order_id == order.id, models.Payment.status == "completed").all())
            amount = min(amount, round(paid_total * 0.5, 2)) if paid_total else amount
            if amount <= 0:
                continue
            db.add(models.Refund(
                refund_number=f"RF-DEMO-{idx+1:03d}", order_id=order.id,
                customer_id=order.customer_id, user_id=actor,
                refund_date=datetime(2026, (idx % 12) + 1, 12, 9, 0, 0), amount=amount,
                currency="PHP", reason=reason, status=rstatus,
                approved_by=(finance_user.id if finance_user and rstatus == "approved" else None),
                approved_at=datetime(2026, (idx % 12) + 1, 13, 9, 0, 0) if rstatus == "approved" else None,
                notes="DEMO sample refund"))
        db.flush()

    # --- Invoices for paid/delivered (paid) and confirmed (sent/outstanding) --
    if db.query(models.Invoice).count() == 0:
        for idx, order in enumerate(db.query(models.ERPOrder).filter(
                models.ERPOrder.status.in_(("paid", "delivered", "confirmed"))).all()):
            is_paid = order.status in ("paid", "delivered")
            paid_amt = float(order.total_amount) if is_paid else 0.0
            db.add(models.Invoice(
                invoice_number=f"INV-DEMO-{idx+1:03d}", order_id=order.id,
                customer_id=order.customer_id, invoice_date=order.order_date,
                due_date=(order.order_date + timedelta(days=30)) if order.order_date else None,
                subtotal=float(order.subtotal), tax_amount=float(order.tax_amount),
                total_amount=float(order.total_amount), amount_paid=paid_amt,
                amount_due=round(float(order.total_amount) - paid_amt, 2),
                status="paid" if is_paid else "sent", notes="DEMO invoice"))
        db.flush()

    # --- Approvals for the pending PO / expense / refund ----------------------
    if db.query(models.Approval).count() == 0:
        pend_po = db.query(models.PurchaseOrder).filter(models.PurchaseOrder.status == "pending_approval").first()
        if pend_po:
            db.add(models.Approval(approval_type="purchase_order", reference_id=pend_po.id,
                                   reference_type="purchase_order", requested_by=actor, status="pending"))
        pend_exp = db.query(models.Expense).filter(models.Expense.status == "pending").first()
        if pend_exp:
            db.add(models.Approval(approval_type="expense", reference_id=pend_exp.id,
                                   reference_type="expense", requested_by=actor, status="pending"))
        pend_ref = db.query(models.Refund).filter(models.Refund.status == "pending").first()
        if pend_ref:
            db.add(models.Approval(approval_type="refund", reference_id=pend_ref.id,
                                   reference_type="refund", requested_by=actor, status="pending"))
        db.flush()

    # --- Notifications for every user -----------------------------------------
    if db.query(models.Notification).count() == 0:
        for user in db.query(models.User).all():
            db.add(models.Notification(
                user_id=user.id, title="Welcome to E-Commerce Revenue ERP (DEMO)",
                message="DEMO notification: your ERP workspace is ready. Explore the Executive Dashboard.",
                type="info"))
            db.add(models.Notification(
                user_id=user.id, title="DEMO: pending approvals may need review",
                message="DEMO notification: check the Approvals page for items waiting for review.",
                type="warning"))
        db.flush()

    # --- Low / out of stock demo adjustments (only if none exist yet) ---------
    lows = [p for p in products if (p.inventory.quantity_on_hand if p.inventory else p.current_stock) <= (p.min_stock_level or 0)
            and (p.inventory.quantity_on_hand if p.inventory else p.current_stock) > 0]
    outs = [p for p in products if (p.inventory.quantity_on_hand if p.inventory else p.current_stock) == 0]
    if not lows and not outs:
        by_sku = {p.sku: p for p in products}
        if "P-B002" in by_sku:
            p = by_sku["P-B002"]
            _adjust_inventory(db, p, max(0, (p.min_stock_level or 5) - 1), "adjustment",
                              "DEMO low-stock adjustment", actor)
        if "P-6002" in by_sku:
            p = by_sku["P-6002"]
            _adjust_inventory(db, p, 0, "adjustment", "DEMO out-of-stock adjustment", actor)
        db.flush()

    # --- Monthly revenue records (upsert; recomputed from live data) ----------
    months = {}
    for o in db.query(models.ERPOrder).filter(models.ERPOrder.status.in_(("confirmed", "paid", "delivered", "shipped"))).all():
        if not o.order_date:
            continue
        key = o.order_date.strftime("%Y-%m")
        rec = months.setdefault(key, {"gross": 0.0, "disc": 0.0, "net": 0.0, "orders": 0, "cogs": 0.0})
        rec["gross"] += float(o.subtotal or 0)
        rec["disc"] += float(o.discount_amount or 0)
        rec["net"] += float(o.total_amount or 0)
        rec["orders"] += 1
        for it in o.items:
            if it.product:
                rec["cogs"] += float(it.product.unit_cost or 0) * it.quantity
    refunds_by_month = {}
    for r in db.query(models.Refund).filter(models.Refund.status == "approved").all():
        if r.refund_date:
            k = r.refund_date.strftime("%Y-%m")
            refunds_by_month[k] = refunds_by_month.get(k, 0.0) + float(r.amount)
    expenses_by_month = {}
    for e in db.query(models.Expense).filter(models.Expense.status == "paid").all():
        if e.expense_date:
            k = e.expense_date.strftime("%Y-%m")
            expenses_by_month[k] = expenses_by_month.get(k, 0.0) + float(e.amount)
    for key, rec in months.items():
        ramount = refunds_by_month.get(key, 0.0)
        net_rev = round(rec["gross"] - rec["disc"] - ramount, 2)
        gross_profit = round(net_rev - rec["cogs"], 2)
        opex = expenses_by_month.get(key, 0.0)
        net_profit = round(gross_profit - opex, 2)
        existing = db.query(models.RevenueRecord).filter(
            models.RevenueRecord.period_type == "monthly",
            models.RevenueRecord.period_label == key).first()
        vals = dict(gross_revenue=round(rec["gross"], 2), discounts=round(rec["disc"], 2),
                    refunds_amount=round(ramount, 2), net_revenue=net_rev,
                    cogs=round(rec["cogs"], 2), gross_profit=gross_profit,
                    operating_expenses=round(opex, 2), net_profit=net_profit,
                    total_orders=rec["orders"],
                    total_customers=db.query(models.Customer).count())
        if existing:
            for f, v in vals.items():
                setattr(existing, f, v)
        else:
            db.add(models.RevenueRecord(record_date=datetime.strptime(key + "-01", "%Y-%m-%d"),
                                       period_type="monthly", period_label=key, **vals))
    db.flush()
