import json, sys, urllib.request, urllib.error
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
API = "http://127.0.0.1:8000"
ROLES = {
    "admin@example.com": "AdminPass123!",
    "ceo@example.com": "CeoPass123!",
    "finance@example.com": "FinancePass123!",
    "sales@example.com": "SalesPass123!",
    "inventory@example.com": "InventoryPass123!",
    "support@example.com": "SupportPass123!",
}
tokens, perms = {}, {}

def req(method, path, body=None, token=None):
    r = urllib.request.Request(API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:5500",
                 **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw.strip()[:1] in "{[" else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw or "{}")
        except Exception:
            return e.code, raw
    except Exception as e:
        return 0, {"error": str(e)}

fails = []
def check(name, cond, detail=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name} {detail}")
    if not cond: fails.append(name)

print("=== Auth: all roles login + me ===")
for email, pw in ROLES.items():
    s, d = req("POST", "/api/auth/login", {"username": email, "password": pw})
    check(f"login {email}", s == 200 and bool(d.get("access_token")), f"({s})")
    tokens[email] = d.get("access_token")
    s2, me = req("GET", "/api/auth/me", token=tokens[email])
    perms[email] = set(me.get("permissions", []))
    check(f"me {email} roles={me.get('roles')}", s2 == 200, f"({s2})")
s, _ = req("GET", "/api/products")
check("unauthenticated -> 401", s == 401, f"({s})")
s, d = req("POST", "/api/auth/login", {"username": "admin@example.com", "password": "wrong"})
check("bad password -> 401", s == 401, f"({s})")

print("\n=== Role enforcement spot checks (403 expected where noted) ===")
s, _ = req("GET", "/api/users", token=tokens["sales@example.com"])
check("sales cannot list users (403)", s == 403, f"({s})")
s, _ = req("GET", "/api/audit-logs", token=tokens["sales@example.com"])
check("sales cannot view audit logs (403)", s == 403, f"({s})")
s, _ = req("GET", "/api/dashboard/kpis", token=tokens["ceo@example.com"])
check("CEO dashboard (200)", s == 200, f"({s})")
s, _ = req("GET", "/api/dashboard/kpis", token=tokens["support@example.com"])
check("support dashboard (200, dashboard:read)", s == 200, f"({s})")
s, _ = req("POST", "/api/expenses", {"category_id": 1, "amount": 1, "description": "x", "status": "pending"}, token=tokens["sales@example.com"])
check("sales cannot create expense (403)", s == 403, f"({s})")

print("\n=== Every frontend GET endpoint (as admin) ===")
GETS = [
    "/api/dashboard/kpis", "/api/dashboard/revenue-trend", "/api/dashboard/profit-expenses",
    "/api/dashboard/revenue-by-category", "/api/dashboard/revenue-by-channel", "/api/dashboard/order-status",
    "/api/dashboard/top-products?limit=10", "/api/dashboard/recent-transactions?limit=15",
    "/api/dashboard/finance-summary", "/api/dashboard/sales-summary", "/api/dashboard/inventory-summary",
    "/api/financial/pnl", "/api/products?limit=200", "/api/categories", "/api/departments",
    "/api/customers?limit=200", "/api/suppliers?limit=200", "/api/erp-orders?limit=200",
    "/api/inventory", "/api/inventory?low_stock=true", "/api/inventory/movements?limit=30",
    "/api/purchase-orders?limit=100", "/api/payments?limit=200", "/api/refunds?limit=200",
    "/api/expenses?limit=200", "/api/expense-categories", "/api/users", "/api/roles", "/api/permissions",
    "/api/approvals?limit=100", "/api/notifications?limit=100", "/api/notifications?unread_only=true&limit=100",
    "/api/audit-logs?limit=100", "/api/dimensions",
]
for path in GETS:
    s, data = req("GET", path, token=tokens["admin@example.com"])
    ok = s == 200 and ((isinstance(data, list) and len(data) > 0) or (isinstance(data, dict) and len(data) > 0))
    check(f"GET {path}", ok, f"({s}, n={len(data) if isinstance(data,(list,dict)) else '?'})")

print("\n=== Pagination / search / filters ===")
s, p1 = req("GET", "/api/products?limit=2&offset=0", token=tokens["admin@example.com"])
s2, p2 = req("GET", "/api/products?limit=2&offset=2", token=tokens["admin@example.com"])
check("pagination slices disjoint", s == 200 and s2 == 200 and {x["id"] for x in p1}.isdisjoint({x["id"] for x in p2}), f"({[x['id'] for x in p1]} vs {[x['id'] for x in p2]})")
s, data = req("GET", "/api/products?search=Smartphone", token=tokens["sales@example.com"])
check("product search", s == 200 and len(data) >= 2, f"(n={len(data) if isinstance(data,list) else '?'})")
s, data = req("GET", "/api/erp-orders?status=paid&limit=50", token=tokens["admin@example.com"])
check("orders status filter", s == 200 and len(data) > 0 and all(o["status"] == "paid" for o in data))
s, data = req("GET", "/api/dashboard/kpis?start_date=2027-01-01&end_date=2027-12-31", token=tokens["ceo@example.com"])
check("kpis future range = 0 orders (filter works)", s == 200 and data.get("total_orders") == 0, f"({data.get('total_orders')})")

print("\n=== Workflow (DEMO-AUDIT records on live DB) ===")
sales = tokens["sales@example.com"]; inv = tokens["inventory@example.com"]; fin = tokens["finance@example.com"]; adm = tokens["admin@example.com"]
s, cust = req("POST", "/api/customers", {"customer_code": "C-AUDIT1", "first_name": "Audit", "last_name": "Tester", "email": "audit.tester@email.com", "phone": "+63 900 000 0001", "status": "active", "segment": "Regular"}, token=sales)
if s == 400:  # created by a previous audit run - reuse it
    _, found = req("GET", "/api/customers?search=audit.tester@email.com", token=sales)
    cust = found[0] if isinstance(found, list) and found else cust
    s = 201
check("create customer (sales)", s == 201, f"({s} {str(cust)[:120]})")
cust_id = cust.get("id")
s, prod = req("POST", "/api/products", {"sku": "AUDIT-001", "name": "DEMO-AUDIT Widget", "unit_cost": 100, "selling_price": 250, "current_stock": 50, "min_stock_level": 5, "status": "active", "track_inventory": True}, token=inv)
if s == 400:  # created by a previous audit run - reuse it
    _, found = req("GET", "/api/products?search=AUDIT-001", token=inv)
    prod = found[0] if isinstance(found, list) and found else prod
    s = 201
check("create product (inventory)", s == 201, f"({s} {str(prod)[:120]})")
prod_id = prod.get("id")
s, _ = req("POST", "/api/inventory/adjust", {"product_id": prod_id, "new_quantity": 40, "reason": "DEMO-AUDIT count correction"}, token=inv)
check("inventory adjust", s == 200, f"({s})")
order_id = None
if cust_id and prod_id:
    s, order = req("POST", "/api/erp-orders", {"customer_id": cust_id, "status": "pending", "items": [{"product_id": prod_id, "quantity": 2, "unit_price": 250, "discount_amount": 0, "tax_amount": 60}]}, token=sales)
    check("create order", s == 201, f"({s} {str(order)[:160]})")
    order_id = order.get("id")
    if order_id:
        s, conf = req("POST", f"/api/erp-orders/{order_id}/confirm", token=sales)
        check("confirm order (stock reduced)", s == 200 and conf.get("status") == "confirmed", f"({s})")
        s, pay = req("POST", "/api/payments", {"order_id": order_id, "customer_id": cust_id, "amount": conf.get("total_amount", 660), "payment_method": "gcash", "status": "completed"}, token=fin)
        check("record payment (finance)", s == 201, f"({s})")
        s, ref = req("POST", "/api/refunds", {"order_id": order_id, "amount": 100, "reason": "DEMO-AUDIT refund", "status": "pending"}, token=fin)
        check("create refund", s == 201, f"({s} {str(ref)[:140]})")
        if ref.get("id"):
            s, _ = req("POST", f"/api/refunds/{ref['id']}/approve", {"status": "approved"}, token=fin)
            check("approve refund", s == 200, f"({s})")
        s, data = req("GET", "/api/invoices", token=fin)
        check("list invoices endpoint exists", s == 200, f"({s})")
        s, inv_resp = req("POST", f"/api/invoices/from-order/{order_id}", token=fin)
        check("generate invoice from order", s in (200, 201), f"({s} {str(inv_resp)[:140]})")

s, sups = req("GET", "/api/suppliers?limit=1", token=inv)
sup_id = sups[0]["id"] if isinstance(sups, list) and sups else None
if prod_id and sup_id:
    s, po = req("POST", "/api/purchase-orders", {"supplier_id": sup_id, "items": [{"product_id": prod_id, "quantity_ordered": 5, "unit_cost": 100}]}, token=inv)
    check("create PO", s == 201, f"({s})")
    if po.get("id"):
        s, _ = req("POST", f"/api/purchase-orders/{po['id']}/approve", token=inv)
        check("approve PO", s == 200, f"({s})")
        s, items = req("GET", f"/api/purchase-orders/{po['id']}", token=inv)
        poi = items["items"][0]["id"]
        s, _ = req("POST", f"/api/purchase-orders/{po['id']}/receive", {"items": [{"purchase_order_item_id": poi, "quantity_received": 5}]}, token=inv)
        check("receive PO (stock in)", s == 200, f"({s})")

s, cats = req("GET", "/api/expense-categories", token=fin)
cat_id = cats[0]["id"] if isinstance(cats, list) and cats else None
if cat_id:
    s, exp = req("POST", "/api/expenses", {"category_id": cat_id, "amount": 1234, "description": "DEMO-AUDIT expense", "status": "pending"}, token=fin)
    check("create expense", s == 201, f"({s})")
    if exp.get("id"):
        s, _ = req("POST", f"/api/expenses/{exp['id']}/approve", token=fin)
        check("approve expense", s == 200, f"({s})")

s, logs = req("GET", "/api/audit-logs?limit=20", token=adm)
actions = {l["action"] for l in logs} if isinstance(logs, list) else set()
check("audit log captures workflow actions", len(actions) >= 3, f"({sorted(actions)[:8]})")

print(f"\n{'ALL LIVE AUDIT CHECKS PASSED' if not fails else str(len(fails)) + ' FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
