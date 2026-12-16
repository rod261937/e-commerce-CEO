import json, sys, urllib.request, urllib.error
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
API = "http://127.0.0.1:8000"
FRONT = "http://127.0.0.1:8000"

def req(method, path, body=None, token=None):
    r = urllib.request.Request(API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:5500",
                 **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw.strip()[:1] in "{[" else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw or "{}")
        except Exception:
            return e.code, raw

fails = []
def check(name, cond, detail=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name} {detail}")
    if not cond:
        fails.append(name)

s, login = req("POST", "/api/auth/login", {"username": "admin@example.com", "password": "AdminPass123!"})
check("admin login", s == 200 and bool(login.get("access_token")), f"({s})")
tok = login.get("access_token")

endpoints = [
    ("/api/dashboard/kpis", "CEO KPIs"),
    ("/api/dashboard/revenue-trend", "revenue trend"),
    ("/api/dashboard/profit-expenses", "profit vs expenses"),
    ("/api/dashboard/revenue-by-category", "revenue by category"),
    ("/api/dashboard/revenue-by-channel", "revenue by channel"),
    ("/api/dashboard/order-status", "order status"),
    ("/api/dashboard/top-products", "top products"),
    ("/api/dashboard/recent-transactions", "recent transactions"),
    ("/api/dashboard/finance-summary", "finance summary"),
    ("/api/dashboard/sales-summary", "sales summary"),
    ("/api/dashboard/inventory-summary", "inventory summary"),
    ("/api/financial/pnl", "P&L"),
    ("/api/products?limit=5", "products"),
    ("/api/categories", "categories"),
    ("/api/departments", "departments"),
    ("/api/customers?limit=5", "customers"),
    ("/api/suppliers?limit=5", "suppliers"),
    ("/api/erp-orders?limit=5", "erp orders"),
    ("/api/inventory", "inventory"),
    ("/api/inventory/movements?limit=5", "movements"),
    ("/api/purchase-orders?limit=5", "purchase orders"),
    ("/api/payments?limit=5", "payments"),
    ("/api/refunds?limit=5", "refunds"),
    ("/api/expenses?limit=5", "expenses"),
    ("/api/expense-categories", "expense categories"),
    ("/api/users", "users"),
    ("/api/roles", "roles"),
    ("/api/permissions", "permissions"),
    ("/api/approvals", "approvals"),
    ("/api/notifications?limit=5", "notifications"),
    ("/api/audit-logs?limit=5", "audit logs"),
    ("/api/dimensions", "dimensions"),
]
for path, label in endpoints:
    s, data = req("GET", path, token=tok)
    if isinstance(data, list):
        detail = f"(n={len(data)})"
        check(label, s == 200 and len(data) > 0, detail)
    elif isinstance(data, dict):
        detail = f"(keys={list(data.keys())[:5]}...)"
        check(label, s == 200 and len(data) > 0, detail)
    else:
        check(label, s == 200, str(data)[:80])

# Specific summary assertions
s, fin = req("GET", "/api/dashboard/finance-summary", token=tok)
check("finance income > 0", fin.get("total_income", 0) > 0, f"({fin.get('total_income')})")
check("finance monthly non-empty", len(fin.get("monthly", [])) > 0, f"({len(fin.get('monthly', []))} months)")
s, sales = req("GET", "/api/dashboard/sales-summary", token=tok)
check("sales total > 0", sales.get("total_sales", 0) > 0, f"({sales.get('total_sales')})")
check("sales top customers non-empty", len(sales.get("top_customers", [])) > 0)
s, inv = req("GET", "/api/dashboard/inventory-summary", token=tok)
check("inventory low+out detected", inv.get("low_stock_count", 0) >= 1 and inv.get("out_of_stock_count", 0) >= 1,
      f"(low={inv.get('low_stock_count')}, out={inv.get('out_of_stock_count')})")
check("inventory value > 0", inv.get("inventory_value", 0) > 0, f"({inv.get('inventory_value')})")

# Filters
s, data = req("GET", "/api/products?category_id=1&limit=10", token=tok)
check("products category filter", s == 200 and all((p.get("category_id") in (1, None)) for p in data) if isinstance(data, list) else False, f"(n={len(data) if isinstance(data, list) else '?'})")
s, data = req("GET", "/api/erp-orders?status=paid&limit=10", token=tok)
check("orders status filter", s == 200 and isinstance(data, list) and len(data) > 0 and all(o.get("status") == "paid" for o in data), f"(n={len(data) if isinstance(data, list) else '?'})")
s, data = req("GET", "/api/dashboard/kpis?start_date=2026-01-01&end_date=2026-12-31", token=tok)
check("kpis date filter", s == 200 and data.get("total_orders", 0) > 0, f"(orders={data.get('total_orders')})")

# Frontend served files reference new endpoints
js = urllib.request.urlopen(FRONT + "/erp-pages.js", timeout=10).read().decode()
check("frontend sales-summary wired", "sales-summary" in js)
check("frontend finance-summary wired", "finance-summary" in js)
check("frontend inventory-summary wired", "inventory-summary" in js)
appjs = urllib.request.urlopen(FRONT + "/app.js", timeout=10).read().decode()
check("frontend recent-transactions wired", "recent-transactions" in appjs)

print(f"\n{'ALL MODULE CHECKS PASSED' if not fails else str(len(fails)) + ' FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
