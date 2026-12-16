"""Tests for DEMO seeding idempotency and dashboard summary endpoints.

Uses a temporary SQLite database (via env vars set before app import),
mirroring test_erp.py. Run: python test_demo_data.py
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
os.environ.setdefault("SUPERADMIN_PASSWORD", "AdminPass123!")
os.environ.setdefault("CEO_PASSWORD", "CeoPass123!")
os.environ.setdefault("FINANCE_PASSWORD", "FinancePass123!")
os.environ.setdefault("SALES_PASSWORD", "SalesPass123!")
os.environ.setdefault("INVENTORY_PASSWORD", "InventoryPass123!")
os.environ.setdefault("SUPPORT_PASSWORD", "SupportPass123!")

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app import models  # noqa: E402
from app.seed_loader import seed_demo_extras  # noqa: E402

client = TestClient(app)
API = "/api"
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}: {detail}")


def counts(db):
    return {
        "suppliers": db.query(models.Supplier).count(),
        "addresses": db.query(models.CustomerAddress).count(),
        "pos": db.query(models.PurchaseOrder).count(),
        "po_items": db.query(models.PurchaseOrderItem).count(),
        "refunds": db.query(models.Refund).count(),
        "invoices": db.query(models.Invoice).count(),
        "expenses": db.query(models.Expense).count(),
        "approvals": db.query(models.Approval).count(),
        "notifications": db.query(models.Notification).count(),
        "revenue_records": db.query(models.RevenueRecord).count(),
        "movements": db.query(models.InventoryMovement).count(),
        "users": db.query(models.User).count(),
        "roles": db.query(models.Role).count(),
    }


print("=== Demo seeding populated all modules ===")
db = SessionLocal()
c1 = counts(db)
for key in ("suppliers", "addresses", "pos", "po_items", "refunds", "invoices",
            "expenses", "approvals", "notifications", "revenue_records", "movements"):
    check(f"{key} populated", c1[key] > 0, f"count={c1[key]}")
check("users preserved (6)", c1["users"] == 6, f"users={c1['users']}")
check("roles preserved (6)", c1["roles"] == 6, f"roles={c1['roles']}")
check("suppliers >= 10", c1["suppliers"] >= 10, f"{c1['suppliers']}")

print("=== Seeding is idempotent ===")
seed_demo_extras(db)
db.commit()
c2 = counts(db)
seed_demo_extras(db)
db.commit()
c3 = counts(db)
check("run2 == run1 (no duplicates)", c2 == c3, f"{c2} vs {c3}")
check("run1 >= initial counts", all(c2[k] >= c1[k] for k in c1), "")
db.close()

print("=== Summary endpoints return real data ===")
resp = client.post(f"{API}/auth/login", json={"username": "admin@example.com", "password": "AdminPass123!"})
token = resp.json()["access_token"]
H = {"Authorization": f"Bearer {token}"}

r = client.get(f"{API}/dashboard/finance-summary", headers=H)
check("finance-summary income > 0", r.status_code == 200 and r.json()["total_income"] > 0, r.text[:200])
check("finance monthly non-empty", len(r.json().get("monthly", [])) > 0)

r = client.get(f"{API}/dashboard/sales-summary", headers=H)
check("sales-summary total > 0", r.status_code == 200 and r.json()["total_sales"] > 0, r.text[:200])
check("sales best sellers non-empty", len(r.json().get("best_sellers", [])) > 0)
check("sales top customers non-empty", len(r.json().get("top_customers", [])) > 0)

r = client.get(f"{API}/dashboard/inventory-summary", headers=H)
check("inventory-summary value > 0", r.status_code == 200 and r.json()["inventory_value"] > 0, r.text[:200])
check("inventory low+out present", r.json()["low_stock_count"] >= 1 and r.json()["out_of_stock_count"] >= 1,
      str(r.json().get("low_stock_count")) + "/" + str(r.json().get("out_of_stock_count")))

r = client.get(f"{API}/inventory/movements?limit=5", headers=H)
check("movements endpoint (route order)", r.status_code == 200 and len(r.json()) > 0, r.text[:200])

r = client.get(f"{API}/dashboard/recent-transactions?limit=15", headers=H)
check("recent transactions non-empty", r.status_code == 200 and len(r.json()) > 0, r.text[:200])

r = client.get(f"{API}/dashboard/kpis", headers=H)
check("CEO KPIs orders > 0", r.status_code == 200 and r.json()["total_orders"] > 0, r.text[:200])

print("=== Regression: inventory adjust (was 500), invoices, granularity ===")
db = SessionLocal()
first_prod = db.query(models.Product).first()
db.close()
r = client.post(f"{API}/inventory/adjust", headers={"Authorization": f"Bearer {token}"},
                json={"product_id": first_prod.id, "new_quantity": 33, "reason": "DEMO regression adjust"})
check("inventory adjust works (was 500)", r.status_code == 200, r.text[:200])

fin_login = client.post(f"{API}/auth/login", json={"username": "finance@example.com", "password": "FinancePass123!"})
FH = {"Authorization": f"Bearer {fin_login.json()['access_token']}"}
db = SessionLocal()
some_order = db.query(models.ERPOrder).filter(models.ERPOrder.status.in_(("paid", "delivered"))).first()
db.close()
r = client.post(f"{API}/invoices/from-order/{some_order.id}", headers=FH)
check("generate invoice from order", r.status_code in (200, 201) and r.json().get("invoice_number", "").startswith("INV-"), r.text[:200])
inv_no = r.json().get("invoice_number")
r2 = client.post(f"{API}/invoices/from-order/{some_order.id}", headers=FH)
check("invoice generation idempotent (same invoice)", r2.json().get("invoice_number") == inv_no, r2.text[:200])
r = client.get(f"{API}/invoices?limit=100", headers=FH)
check("list invoices", r.status_code == 200 and len(r.json()) > 0, r.text[:200])

for gran, needle in [("daily", "-"), ("weekly", "W"), ("monthly", "-"), ("annual", "")]:
    r = client.get(f"{API}/dashboard/revenue-trend?granularity={gran}", headers=H)
    ok = r.status_code == 200
    if ok and gran == "annual":
        ok = all(len(x["date"]) == 4 for x in r.json())
    if ok and gran == "weekly":
        ok = all("W" in x["date"] for x in r.json())
    check(f"revenue-trend granularity={gran}", ok, r.text[:160])
r = client.get(f"{API}/dashboard/revenue-trend?granularity=bogus", headers=H)
check("bogus granularity -> 400", r.status_code == 400, f"({r.status_code})")

# Regression: revenue-by-channel with BOTH date bounds used to 500 (double
# dim_date join) and blanked the whole dashboard via Promise.all.
r = client.get(f"{API}/dashboard/revenue-by-channel?start_date=2026-01-01&end_date=2026-12-31", headers=H)
check("revenue-by-channel with both dates (was 500)", r.status_code == 200, r.text[:200])
r = client.get(f"{API}/dashboard/revenue-by-channel?start_date=2026-01-01", headers=H)
check("revenue-by-channel start only", r.status_code == 200, r.text[:200])
r = client.get(f"{API}/dashboard/revenue-by-channel?end_date=2026-12-31", headers=H)
check("revenue-by-channel end only", r.status_code == 200, r.text[:200])

print(f"\nRESULTS: {passed} passed, {failed} failed out of {passed + failed}")
try:
    os.remove(TMP_DB_PATH)
except OSError:
    pass
if failed:
    raise SystemExit(1)
