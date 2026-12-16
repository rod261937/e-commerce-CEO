import json, sys, urllib.request, urllib.error
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
BASE = "http://127.0.0.1:8000"
fails = []

def check(name, cond, detail=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name} {detail}")
    if not cond: fails.append(name)

def get(path, token=None):
    r = urllib.request.Request(BASE + path, headers={"Origin": BASE, **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

def req(method, path, body=None, token=None):
    r = urllib.request.Request(BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw.strip()[:1] in "{[" else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw or "{}")
        except Exception: return e.code, raw

# Wait for startup
import time
up = False
for _ in range(20):
    try:
        s, _ = get("/api/health")
        if s == 200: up = True; break
    except Exception: pass
    time.sleep(3)
check("backend up on 8000", up)

# Homepage must be the ERP website, not JSON/Swagger
s, html = get("/")
check("GET / serves ERP homepage HTML", s == 200 and "<!DOCTYPE html>" in html and "loginForm" in html, f"({s}, {len(html)} chars)")
check("homepage is NOT swagger", "swagger-ui" not in html.lower())
check("homepage has app shell + sidebar", "appView" in html and "sidebar" in html)
for sec in ["dashboard","sales","orders","products","inventory","customers","suppliers","purchasing","analytics","invoices","reports","users","settings"]:
    check(f"sidebar+page for {sec}", f'data-section="{sec}"' in html and f'id="page-{sec}"' in html)

# Static assets served same-origin
for asset, needle in [("/app.js", "checkApiHealth"), ("/erp-pages.js", "loadInvoicesPage"), ("/styles.css", ".sidebar"), ("/vendor/chart.min.js", "Chart")]:
    s, body = get(asset)
    check(f"asset {asset}", s == 200 and needle in body, f"({s}, {len(body)} chars)")

s, js = get("/app.js")
check("app.js same-origin API base logic", 'location.port === "8000"' in js and "API_DISPLAY" in js)

# Same-origin API flow (no CORS needed, but must work)
s, login = req("POST", "/api/auth/login", {"username": "ceo@example.com", "password": "CeoPass123!"})
check("same-origin CEO login", s == 200 and bool(login.get("access_token")), f"({s})")
tok = login.get("access_token")
s, k = req("GET", "/api/dashboard/kpis", token=tok)
check("same-origin KPIs real data", s == 200 and k.get("total_orders", 0) > 0, f"(orders={k.get('total_orders')}, net={k.get('net_revenue')})")
s, inv = req("GET", "/api/invoices?limit=5", token=tok)
check("invoices list (CEO via dashboard:read)", s == 200 and isinstance(inv, list), f"({s})")

# Swagger still available (but homepage is the site)
s, docs = get("/docs")
check("swagger still at /docs", s == 200 and "swagger" in docs.lower(), f"({s})")

print(f"\n{'ALL FRONTEND CHECKS PASSED' if not fails else str(len(fails)) + ' FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
