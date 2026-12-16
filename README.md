# E-Commerce Revenue System (ERP)

Course: ITD 100.1
Presentation Date: December 16, 2026
Backend: Python, FastAPI, SQLAlchemy, Pydantic, Uvicorn, SQLite
Frontend: HTML5, CSS3, JavaScript, Chart.js
Database Model: Snowflake Schema (dimensional model)

## 1. Project Overview

The E-Commerce Revenue System (ERP) is a complete, database-driven revenue
management application for an online business. It allows management to monitor,
manage, calculate, and analyze revenue using a dimensional database model.

The system demonstrates how an e-commerce business stores transactional data and
analyzes it through a Snowflake Schema, with a clear comparison to the Star Schema.

What management can understand:
- Total sales revenue, gross revenue, net revenue
- Discounts, tax collected, shipping revenue, refunds
- Orders, customers, product performance, category performance
- Payment channel performance, revenue trends

## 2. Project Objectives

- Store e-commerce transactional data in a normalized dimensional model.
- Analyze revenue through KPIs, trend charts, and dimensional breakdowns.
- Provide working order creation with gross/discount/tax/shipping/net math.
- Provide working refund recording with refundable-balance enforcement.
- Expose all functionality through a REST API (FastAPI) with Swagger docs.
- Render a professional dashboard consuming real backend API data.

## 3. System Features

Dashboard: KPI cards, revenue trend, by-category, by-channel, order-performance charts, filters
Orders: Create orders with calculation breakdown, order history, search, status filter
Products: Product catalogue listing
Customers: Customer listing
Revenue Analytics: Multi-dimensional revenue analysis with filters
Refunds: Record refunds, refundable-balance enforcement, refund history
Reports: Daily/Monthly/Annual revenue, by category/channel/customer, refund summary, CSV export
Database Information: Snowflake Schema documentation and table inventory
Settings: API connection test, database reset and re-seed

## 4. Technologies Used

Backend: Python 3, FastAPI, SQLAlchemy 2.x, Pydantic, Uvicorn, SQLite (default), PostgreSQL via DATABASE_URL
Frontend: HTML5, CSS3, vanilla JavaScript, Chart.js (via CDN)
Docs: Swagger UI at /docs
Currency: Philippine Peso (PHP)

## 5. Database Design - Snowflake Schema

Central Fact Table: fact_revenue_lines (revenue_line_id, order_id, date_key, customer_key, product_key, payment_channel_key, quantity, unit_price, gross_amount, discount_amount, tax_amount, shipping_amount, net_amount, order_status)

Dimension Tables:
- dim_date: date_key, full_date, day, month, month_name, quarter, year
- dim_customer: customer_key, customer_id, customer_name, email, city, customer_segment
- dim_product: product_key, product_id, product_name, category_key, department_key, unit_cost, selling_price
- dim_category: category_key, category_name, department_key
- dim_department: department_key, department_name
- dim_payment_channel: payment_channel_key, channel_name

Refund Fact Table: fact_refunds (refund_id, order_id, revenue_line_id, date_key, customer_key, product_key, refund_amount, refund_reason, refund_status)

Schema Hierarchy (Snowflake):
fact_revenue_lines -> dim_product -> dim_category -> dim_department
fact_revenue_lines -> dim_date
fact_revenue_lines -> dim_customer
fact_revenue_lines -> dim_payment_channel
fact_refunds -> fact_revenue_lines (revenue_line_id)

Star Schema vs. Snowflake Schema:
- Fact Table: holds measurable events (revenue lines, refunds), foreign keys to dimensions, additive measures.
- Dimension Table: descriptive attributes (product, customer, date, channel) used for filtering/grouping.
- Star Schema: fact table connects directly to flat, denormalized dimensions.
- Snowflake Schema: dimensions normalized (dim_category -> dim_department), less redundancy, more joins.

Why Snowflake: to demonstrate a normalized dimensional model, eliminate category/department duplication, and clearly show hierarchy (product -> category -> department) for the ITD 100.1 presentation. Scripts: database/schema.sql, database/seed.sql, database/analytics_queries.sql.

## 6. Installation and Running

Prerequisites: Python 3.9+, pip

Backend:
cd "C:\ROD PROJECK\E-Commerce Revenue ERP System\backend"
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

Backend Swagger: http://127.0.0.1:8000/docs
Backend health: http://127.0.0.1:8000/api/health

Frontend:
Serve frontend on port 5500:
cd "C:\ROD PROJECK\E-Commerce Revenue ERP System\frontend"
python -m http.server 5500
Open: http://127.0.0.1:5500

Or double-click frontend/index.html.

Verify: backend running, Swagger loads, frontend shows green API Connected, KPIs and charts populate from the database.

## 7. API Endpoints

All under /api. Full docs at /docs.

System: GET /api/health, GET /api/dimensions
Analytics (filters: start_date, end_date, category, channel): GET /api/analytics/kpis, /api/analytics/revenue-trend, /api/analytics/by-category, /api/analytics/by-channel
Orders: GET /api/orders, GET /api/orders/{order_id}, POST /api/orders
Refunds: POST /api/orders/{order_id}/refund, GET /api/refunds
Administration: POST /api/admin/reset-seed

## 8. Order Calculation (Demonstration Policy)

Amounts in Philippine Peso (PHP). Rates are sample rates for ITD 100.1 presentation only - not official tax rules.
Gross Amount = Quantity x Unit Price
Tax = Gross x 12%
Shipping = PHP 100 flat; FREE if Gross >= PHP 2,000
Net Amount = Gross - Discount + Tax + Shipping

Configure via backend/.env: TAX_RATE, SHIPPING_FLAT_RATE, SHIPPING_FREE_THRESHOLD.

## 9. Testing

Automated tests: backend/test_api.py (temporary SQLite database).
Run: cd backend && python -m pytest test_api.py -v
Or: python test_api.py

Manual checklist:
- Backend starts; /docs loads (Swagger)
- /api/health returns database connected
- Frontend shows green API Connected
- KPI cards show non-zero database values
- Charts render real data
- Create order -> appears in list, KPIs update
- Create refund -> appears in list; over-refund rejected
- Filters update KPIs and charts
- CSV export downloads
- Reset and re-seed restores sample data

## 10. Presentation Explanation

For my ITD 100.1 project, I built an E-Commerce Revenue System - an ERP that lets an online business monitor, manage, calculate, and analyze its revenue.

The backend is a FastAPI REST API with SQLAlchemy and SQLite (PostgreSQL-ready via environment config). It implements a full Snowflake Schema: a central fact_revenue_lines table connected to dimensions - dim_date, dim_customer, dim_payment_channel directly, and dim_product -> dim_category -> dim_department hierarchically - plus a fact_refunds fact table.

Three things to demonstrate:
1. The backend API - live Swagger documentation at /docs with real endpoints for orders, refunds, and analytics.
2. The dimensional model - the Snowflake Schema in database/schema.sql, contrasted with a Star Schema.
3. The frontend dashboard - a professional ERP UI consuming real database-driven data via the API: KPI cards, Chart.js visualizations, order creation with gross/discount/tax/shipping/net math, refund management with balance enforcement, and CSV-exportable reports.

Every figure on the dashboard comes from the database through the API - there are no hardcoded dashboard numbers.

## 11. Project Structure

ecommerce_revenue_erp/
database/ schema.sql, seed.sql, analytics_queries.sql
backend/ app/ (__init__.py, main.py, database.py, models.py, schemas.py, seed_loader.py, routers/ (__init__.py, system.py, orders.py, analytics.py, refunds.py, admin.py)), requirements.txt, .env.example, test_api.py
frontend/ index.html, styles.css, app.js
README.md, .gitignore

## 12. Troubleshooting

Backend wont start: pip install -r requirements.txt; ensure port 8000 is free
Frontend shows API Disconnected: confirm backend running on port 8000
Charts dont render: confirm Chart.js CDN reachable (internet required)
Order creation fails on date: use a date in dim_date (e.g. 2026-12-16)
Refund rejected: amount exceeds remaining refundable balance (net - approved refunds)

Presentation URLs:
Frontend: http://127.0.0.1:5500
Backend Swagger: http://127.0.0.1:8000/docs


---

# ERP v2.0 - Full E-Commerce ERP with CEO Executive Management

## Authentication (JWT + RBAC)
- Login page at the frontend root. API: POST /api/auth/login (username/email + password), returns a JWT (HS256, ACCESS_TOKEN_EXPIRE_MINUTES from .env).
- Passwords are hashed with bcrypt. Accounts lock for 30 minutes after 5 failed logins.
- Roles: super_admin, ceo, finance_manager, sales_manager, inventory_manager, customer_service (seeded from .env; override passwords in backend/.env - never commit it).
- Development logins: admin@example.com/AdminPass123!, ceo@example.com/CeoPass123!, finance@example.com/FinancePass123!, sales@example.com/SalesPass123!, inventory@example.com/InventoryPass123!, support@example.com/SupportPass123!

## ERP Modules (all wired to real APIs)
Executive Dashboard (14 KPIs, 6 charts, Today/Week/Month/Year/custom filters), Sales & Orders (inventory-validated, confirm reduces stock), Products (CRUD + SKU), Categories & Departments, Inventory (adjustments, movements, low-stock), Customers, Suppliers, Purchasing (PO approve/receive into inventory), Payments, Refunds (validated against paid amounts, approval workflow), Expenses (approval), Financial Management & P&L, Revenue Analytics (incl. Snowflake channel data), Reports with CSV export, User Management, Approvals, Notifications, Audit Logs, Database Information, System Settings (change password).

## Financial policy (PHP)
Gross Revenue = sum of eligible sales subtotals. Net Revenue = Gross Revenue - Discounts - Approved Refunds. COGS = sum(unit_cost x qty). Gross Profit = Net Revenue - COGS. Net Profit = Gross Profit - Operating Expenses (paid). Tax (12% demo) and shipping (PHP 100 flat, free >= PHP 2,000) are collected from customers and excluded from net revenue; they are demonstration rates only, not official tax rules.

## New API surface (all protected except /api/health and /api/auth/login)
Auth: /api/auth/login|logout|me|change-password|forgot-password|reset-password|register, /api/users, /api/roles, /api/permissions
Catalog: /api/products, /api/categories, /api/departments, /api/suppliers
Inventory: /api/inventory, /api/inventory/adjust, /api/inventory/movements
Purchasing: /api/purchase-orders (+ /approve, /receive)
Sales: /api/erp-orders (+ /confirm, /cancel)
Finance: /api/payments, /api/refunds (+ /approve), /api/expenses (+ /approve), /api/expense-categories, /api/financial/pnl
Executive: /api/dashboard/kpis|revenue-trend|profit-expenses|revenue-by-category|revenue-by-channel|order-status|top-products
System: /api/audit-logs, /api/notifications, /api/approvals, /api/dimensions
Legacy Snowflake endpoints from v1 (/api/analytics/*, /api/orders, /api/admin/reset-seed) were superseded by the authenticated ERP equivalents above; the dimensional tables themselves are preserved and still power channel/category analytics.

## Verified (automated)
- backend/test_erp.py: 66 passed, 0 failed (auth, RBAC, CRUD, orders, inventory, refunds, payments, expenses, dashboard, purchasing, suppliers, audit logs)
- backend/test_api.py: compatibility checks passed (health, dimensions auth)
- Live HTTP smoke test: CEO login -> KPIs (18 seeded orders) -> products; unauthenticated access returns 401; Swagger /docs 200; frontend + vendored Chart.js served locally.

## SSL note (DEPTH_ZERO_SELF_SIGNED_CERT)
Diagnosis with certificate verification intact (ssl + certifi bundle): PyPI, jsDelivr and Google Fonts all returned HTTP 200, so the earlier self-signed-certificate error was not reproducible from Python - it likely came from a Node/browser trust store or a transient intercepting proxy. Verification was NOT disabled. Chart.js is now vendored locally (frontend/vendor/chart.min.js, fetched over verified TLS), so the dashboard no longer depends on CDN TLS at runtime.

