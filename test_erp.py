"""Automated tests for the full E-Commerce Revenue ERP.

Runs against a temporary SQLite database. Covers authentication, RBAC,
product CRUD, orders, inventory, refunds, payments, expenses, and dashboard.
"""

import os
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
TMP_DB_PATH = tmp_db.name
tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB_PATH}"
os.environ["CORS_ORIGINS"] = "*"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-do-not-use-in-production"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["SUPERADMIN_EMAIL"] = "admin@example.com"
os.environ["SUPERADMIN_PASSWORD"] = "AdminPass123!"
os.environ["CEO_EMAIL"] = "ceo@example.com"
os.environ["CEO_PASSWORD"] = "CeoPass123!"
os.environ["FINANCE_EMAIL"] = "finance@example.com"
os.environ["FINANCE_PASSWORD"] = "FinancePass123!"
os.environ["SALES_EMAIL"] = "sales@example.com"
os.environ["SALES_PASSWORD"] = "SalesPass123!"
os.environ["INVENTORY_EMAIL"] = "inventory@example.com"
os.environ["INVENTORY_PASSWORD"] = "InventoryPass123!"
os.environ["SUPPORT_EMAIL"] = "support@example.com"
os.environ["SUPPORT_PASSWORD"] = "SupportPass123!"

from fastapi.testclient import TestClient  # noqa: E402

# Import after env vars are set
from app.main import app  # noqa: E402

client = TestClient(app)
API = "/api"

passed = 0
failed = 0
failures = []

# Store tokens
tokens = {}


def _check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        failures.append((name, detail))
        print(f"  FAIL  {name}: {detail}")


def login(email, password):
    resp = client.post(f"{API}/auth/login", json={"username": email, "password": password})
    if resp.status_code == 200:
        data = resp.json()
        tokens[email] = data["access_token"]
        return data["access_token"]
    print(f"    Login failed for {email}: {resp.status_code} {resp.text}")
    return None


def auth_header(email):
    return {"Authorization": f"Bearer {tokens.get(email, '')}"}


# ===========================================================================
# TESTS
# ===========================================================================
print("\n=== 1. Health ===")
resp = client.get(f"{API}/health")
_check("health ok", resp.status_code == 200, resp.text)

print("\n=== 2. Authentication ===")
# Login all default accounts
for email, pw in [
    ("admin@example.com", "AdminPass123!"),
    ("ceo@example.com", "CeoPass123!"),
    ("finance@example.com", "FinancePass123!"),
    ("sales@example.com", "SalesPass123!"),
    ("inventory@example.com", "InventoryPass123!"),
    ("support@example.com", "SupportPass123!"),
]:
    token = login(email, pw)
    _check(f"login {email}", token is not None, "no token")

# Invalid credentials
resp = client.post(f"{API}/auth/login", json={"username": "admin@example.com", "password": "wrong"})
_check("invalid credentials rejected", resp.status_code == 401, resp.text)

# Get me
resp = client.get(f"{API}/auth/me", headers=auth_header("admin@example.com"))
_check("get me admin", resp.status_code == 200, resp.text)
if resp.status_code == 200:
    data = resp.json()
    _check("admin is superuser", data.get("is_superuser") is True, str(data))
    _check("admin has super_admin role", "super_admin" in data.get("roles", []), str(data.get("roles")))

# Protected endpoint without token
resp = client.get(f"{API}/auth/me")
_check("no token rejected", resp.status_code == 401, resp.text)

# Logout
resp = client.post(f"{API}/auth/logout", headers=auth_header("admin@example.com"))
_check("logout works", resp.status_code == 200, resp.text)

print("\n=== 3. RBAC - Roles & Permissions ===")
# Admin can list users
resp = client.get(f"{API}/users", headers=auth_header("admin@example.com"))
_check("admin lists users", resp.status_code == 200, resp.text)
if resp.status_code == 200:
    users = resp.json()
    _check("users list non-empty", len(users) >= 6, f"got {len(users)}")

# Sales manager cannot list users (forbidden)
resp = client.get(f"{API}/users", headers=auth_header("sales@example.com"))
_check("sales cannot list users", resp.status_code == 403, resp.text)

# Admin can list roles
resp = client.get(f"{API}/roles", headers=auth_header("admin@example.com"))
_check("admin lists roles", resp.status_code == 200, resp.text)

print("\n=== 4. Products CRUD ===")
# Sales manager creates product
resp = client.post(f"{API}/products", headers=auth_header("sales@example.com"), json={
    "sku": "TEST-001",
    "name": "Test Widget",
    "selling_price": 999.0,
    "unit_cost": 500.0,
    "current_stock": 100,
    "min_stock_level": 10,
    "status": "active",
    "track_inventory": True,
})
_check("sales creates product", resp.status_code == 201, resp.text)
product_id = None
if resp.status_code == 201:
    product_id = resp.json()["id"]

# List products
resp = client.get(f"{API}/products", headers=auth_header("sales@example.com"))
_check("list products", resp.status_code == 200, resp.text)
if resp.status_code == 200:
    _check("products non-empty", len(resp.json()) > 0, "empty list")

# Get product
if product_id:
    resp = client.get(f"{API}/products/{product_id}", headers=auth_header("sales@example.com"))
    _check("get product", resp.status_code == 200, resp.text)

# Update product
if product_id:
    resp = client.put(f"{API}/products/{product_id}", headers=auth_header("sales@example.com"), json={
        "selling_price": 1099.0,
    })
    _check("update product", resp.status_code == 200, resp.text)

# Inventory
resp = client.get(f"{API}/inventory", headers=auth_header("inventory@example.com"))
_check("list inventory", resp.status_code == 200, resp.text)

# Low stock
resp = client.get(f"{API}/inventory?low_stock=true", headers=auth_header("inventory@example.com"))
_check("low stock filter", resp.status_code == 200, resp.text)

print("\n=== 5. Customers ===")
resp = client.post(f"{API}/customers", headers=auth_header("sales@example.com"), json={
    "customer_code": "C-999",
    "first_name": "Test",
    "last_name": "Customer",
    "email": "test.customer@email.com",
    "status": "active",
    "segment": "Regular",
})
_check("sales creates customer", resp.status_code == 201, resp.text)
customer_id = resp.json()["id"] if resp.status_code == 201 else None

resp = client.get(f"{API}/customers", headers=auth_header("sales@example.com"))
_check("list customers", resp.status_code == 200, resp.text)

print("\n=== 6. Orders ===")
# Sales manager creates order (need product with stock)
resp = client.get(f"{API}/products", headers=auth_header("sales@example.com"))
products = resp.json() if resp.status_code == 200 else []
test_product = None
for p in products:
    if p.get("sku") == "TEST-001":
        test_product = p
        break

if test_product and customer_id:
    resp = client.post(f"{API}/erp-orders", headers=auth_header("sales@example.com"), json={
        "customer_id": customer_id,
        "status": "pending",
        "items": [
            {
                "product_id": test_product["id"],
                "quantity": 2,
                "unit_price": test_product["selling_price"],
                "discount_amount": 0,
                "tax_amount": 0,
            }
        ],
    })
    _check("sales creates order", resp.status_code == 201, resp.text)
    order_id = resp.json()["id"] if resp.status_code == 201 else None

    if order_id:
        # Confirm order (reduces inventory)
        resp = client.post(f"{API}/erp-orders/{order_id}/confirm", headers=auth_header("sales@example.com"))
        _check("confirm order", resp.status_code == 200, resp.text)

        # Get order
        resp = client.get(f"{API}/erp-orders/{order_id}", headers=auth_header("sales@example.com"))
        _check("get order", resp.status_code == 200, resp.text)

        # List orders
        resp = client.get(f"{API}/erp-orders", headers=auth_header("sales@example.com"))
        _check("list orders", resp.status_code == 200, resp.text)

# Insufficient stock test
if test_product:
    resp = client.post(f"{API}/erp-orders", headers=auth_header("sales@example.com"), json={
        "customer_id": customer_id,
        "status": "pending",
        "items": [
            {
                "product_id": test_product["id"],
                "quantity": 999999,
                "unit_price": test_product["selling_price"],
                "discount_amount": 0,
                "tax_amount": 0,
            }
        ],
    })
    _check("insufficient stock rejected", resp.status_code == 400, resp.text)

print("\n=== 7. Refunds ===")
# Finance creates refund (need a confirmed order)
resp = client.get(f"{API}/erp-orders?status=confirmed", headers=auth_header("finance@example.com"))
confirmed_orders = resp.json() if resp.status_code == 200 else []
if confirmed_orders:
    order = confirmed_orders[0]
    # Record payment first so there is a refundable amount
    pay_resp = client.post(f"{API}/payments", headers=auth_header("finance@example.com"), json={
        "order_id": order["id"],
        "customer_id": order.get("customer_id"),
        "amount": order["total_amount"],
        "payment_method": "credit_card",
        "status": "completed",
    })
    _check("finance records payment (pre-refund)", pay_resp.status_code == 201, pay_resp.text)
    resp = client.post(f"{API}/refunds", headers=auth_header("finance@example.com"), json={
        "order_id": order["id"],
        "amount": 100.0,
        "reason": "Test refund",
        "status": "pending",
    })
    _check("finance creates refund", resp.status_code == 201, resp.text)
    refund_id = resp.json()["id"] if resp.status_code == 201 else None

    if refund_id:
        # Approve refund
        resp = client.post(f"{API}/refunds/{refund_id}/approve", headers=auth_header("finance@example.com"), json={
            "status": "approved",
        })
        _check("approve refund", resp.status_code == 200, resp.text)

# Over-refund test
if confirmed_orders:
    order = confirmed_orders[0]
    # Get total paid
    resp = client.get(f"{API}/payments", headers=auth_header("finance@example.com"))
    payments = resp.json() if resp.status_code == 200 else []
    order_payments = [p for p in payments if p.get("order_id") == order["id"]]
    total_paid = sum(float(p["amount"]) for p in order_payments if p["status"] == "completed")

    if total_paid > 0:
        # Try to refund more than paid
        resp = client.post(f"{API}/refunds", headers=auth_header("finance@example.com"), json={
            "order_id": order["id"],
            "amount": total_paid + 10000.0,
            "reason": "Over refund",
            "status": "pending",
        })
        _check("over-refund rejected", resp.status_code == 400, resp.text)

print("\n=== 8. Payments ===")
resp = client.get(f"{API}/payments", headers=auth_header("finance@example.com"))
_check("list payments", resp.status_code == 200, resp.text)

# Create payment
if confirmed_orders:
    order = confirmed_orders[0]
    resp = client.post(f"{API}/payments", headers=auth_header("finance@example.com"), json={
        "order_id": order["id"],
        "customer_id": order.get("customer_id"),
        "amount": order["total_amount"],
        "payment_method": "credit_card",
        "status": "completed",
    })
    _check("finance creates payment", resp.status_code == 201, resp.text)

print("\n=== 9. Expenses ===")
# Finance creates expense category
resp = client.post(f"{API}/expense-categories", headers=auth_header("finance@example.com"), json={
    "name": "Utilities",
    "description": "Office utilities",
    "status": "active",
})
_check("create expense category", resp.status_code in (201, 400), resp.text)

# Finance creates expense
resp = client.post(f"{API}/expenses", headers=auth_header("finance@example.com"), json={
    "category_id": 1,
    "amount": 5000.0,
    "description": "Monthly electricity",
    "vendor": "Meralco",
    "status": "pending",
})
_check("finance creates expense", resp.status_code == 201, resp.text)

# Finance approves expense
expenses = client.get(f"{API}/expenses", headers=auth_header("finance@example.com")).json() if client.get(f"{API}/expenses", headers=auth_header("finance@example.com")).status_code == 200 else []
if expenses:
    exp = expenses[0]
    resp = client.post(f"{API}/expenses/{exp['id']}/approve", headers=auth_header("finance@example.com"))
    _check("approve expense", resp.status_code == 200, resp.text)

print("\n=== 10. Dashboard / Analytics ===")
resp = client.get(f"{API}/dashboard/kpis", headers=auth_header("ceo@example.com"))
_check("CEO dashboard KPIs", resp.status_code == 200, resp.text)
if resp.status_code == 200:
    kpis = resp.json()
    for key in ["total_revenue", "net_revenue", "total_orders", "total_customers",
                "total_products", "gross_profit", "net_profit", "total_expenses",
                "average_order_value", "profit_margin"]:
        _check(f"KPI has {key}", key in kpis, f"missing {key}")

# Sales manager can access dashboard
resp = client.get(f"{API}/dashboard/kpis", headers=auth_header("sales@example.com"))
_check("sales dashboard access", resp.status_code == 200, resp.text)

# Revenue trend
resp = client.get(f"{API}/dashboard/revenue-trend", headers=auth_header("ceo@example.com"))
_check("revenue trend", resp.status_code == 200, resp.text)

# Revenue by category
resp = client.get(f"{API}/dashboard/revenue-by-category", headers=auth_header("ceo@example.com"))
_check("revenue by category", resp.status_code == 200, resp.text)

# Revenue by channel
resp = client.get(f"{API}/dashboard/revenue-by-channel", headers=auth_header("ceo@example.com"))
_check("revenue by channel", resp.status_code == 200, resp.text)

# P&L
resp = client.get(f"{API}/financial/pnl", headers=auth_header("finance@example.com"))
_check("P&L report", resp.status_code == 200, resp.text)

print("\n=== 11. Suppliers & Purchasing ===")
# Inventory manager creates supplier
resp = client.post(f"{API}/suppliers", headers=auth_header("inventory@example.com"), json={
    "supplier_code": "SUP-999",
    "company_name": "Test Supplier",
    "contact_person": "Test Contact",
    "email": "test@supplier.com",
    "status": "active",
})
_check("inventory creates supplier", resp.status_code == 201, resp.text)

# List suppliers
resp = client.get(f"{API}/suppliers", headers=auth_header("inventory@example.com"))
_check("list suppliers", resp.status_code == 200, resp.text)

# Create purchase order
suppliers_list = client.get(f"{API}/suppliers", headers=auth_header("inventory@example.com")).json() if client.get(f"{API}/suppliers", headers=auth_header("inventory@example.com")).status_code == 200 else []
if suppliers_list:
    sup = suppliers_list[0]
    resp = client.post(f"{API}/purchase-orders", headers=auth_header("inventory@example.com"), json={
        "supplier_id": sup["id"],
        "notes": "Test PO",
        "items": [
            {
                "product_id": test_product["id"] if test_product else 1,
                "quantity_ordered": 10,
                "unit_cost": 500.0,
            }
        ],
    })
    _check("inventory creates PO", resp.status_code == 201, resp.text)
    po_id = resp.json()["id"] if resp.status_code == 201 else None

    if po_id:
        # Approve PO
        resp = client.post(f"{API}/purchase-orders/{po_id}/approve", headers=auth_header("inventory@example.com"))
        _check("approve PO", resp.status_code == 200, resp.text)

# Categories
resp = client.get(f"{API}/categories", headers=auth_header("inventory@example.com"))
_check("list categories", resp.status_code == 200, resp.text)

# Departments
resp = client.get(f"{API}/departments", headers=auth_header("inventory@example.com"))
_check("list departments", resp.status_code == 200, resp.text)

print("\n=== 12. Audit Logs ===")
resp = client.get(f"{API}/audit-logs", headers=auth_header("admin@example.com"))
_check("admin lists audit logs", resp.status_code == 200, resp.text)

# Sales manager cannot view audit logs
resp = client.get(f"{API}/audit-logs", headers=auth_header("sales@example.com"))
_check("sales cannot view audit logs", resp.status_code == 403, resp.text)

print("\n=== 13. Dimensions (legacy) ===")
resp = client.get(f"{API}/dimensions", headers=auth_header("admin@example.com"))
_check("dimensions endpoint", resp.status_code == 200, resp.text)

print("\n=== 14. Duplicate user registration ===")
resp = client.post(f"{API}/auth/register", headers=auth_header("admin@example.com"), json={
    "username": "admin",
    "email": "admin@example.com",
    "full_name": "Duplicate",
    "password": "Pass123!",
    "role_ids": [],
})
_check("duplicate user rejected", resp.status_code == 400, resp.text)

print(f"\n{'='*50}")
print(f"RESULTS: {passed} passed, {failed} failed out of {passed + failed}")
if failures:
    print("\nFailures:")
    for name, detail in failures:
        print(f"  - {name}: {detail}")

# Cleanup
try:
    os.remove(TMP_DB_PATH)
except OSError:
    pass

if failed:
    raise SystemExit(1)
