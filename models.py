"""SQLAlchemy ORM models for the E-Commerce Revenue ERP.

PART 1 - DIMENSIONAL MODEL (Snowflake Schema) - preserved from original:
    fact_revenue_lines -> dim_product -> dim_category -> dim_department
    fact_revenue_lines -> dim_date
    fact_revenue_lines -> dim_customer
    fact_revenue_lines -> dim_payment_channel
    fact_refunds -> fact_revenue_lines (revenue_line_id)

PART 2 - ERP OPERATIONAL MODEL (Relational):
    users, roles, permissions, user_roles, role_permissions
    customers, customer_addresses
    suppliers, categories, departments
    products, inventory, inventory_movements
    purchase_orders, purchase_order_items
    erp_orders, order_items
    payments, refunds
    expenses, expense_categories
    revenue_records, invoices
    approvals, notifications, audit_logs

All monetary values are stored in Philippine Peso (₱).
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Text, ForeignKey, DateTime,
    Boolean, UniqueConstraint, Index, and_, func
)
from sqlalchemy.orm import foreign
from sqlalchemy.orm import relationship

from .database import Base

# ===========================================================================
# AUTHENTICATION & AUTHORIZATION
# ===========================================================================

class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True, index=True)
    display_name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    is_system = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user_roles = relationship("UserRole", back_populates="role", cascade="all, delete-orphan")
    role_permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True, index=True)
    display_name = Column(String(150), nullable=False)
    resource = Column(String(50), nullable=False)
    action = Column(String(50), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    role_permissions = relationship("RolePermission", back_populates="permission", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True, index=True)
    email = Column(String(200), nullable=False, unique=True, index=True)
    full_name = Column(String(200), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    password_changed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_login_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user_roles = relationship("UserRole", back_populates="user", foreign_keys="UserRole.user_id", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user")
    notifications = relationship("Notification", back_populates="user")
    erp_orders = relationship("ERPOrder", back_populates="user")
    payments = relationship("Payment", back_populates="user")
    refunds = relationship("Refund", back_populates="user", foreign_keys="Refund.user_id")
    expenses = relationship("Expense", back_populates="user", foreign_keys="Expense.user_id")
    purchase_orders = relationship("PurchaseOrder", back_populates="creator", foreign_keys="PurchaseOrder.created_by")
    inventory_movements = relationship("InventoryMovement", back_populates="creator", foreign_keys="InventoryMovement.created_by")
    approvals = relationship("Approval", back_populates="requester", foreign_keys="Approval.requested_by")
    approvals_given = relationship("Approval", back_populates="approver", foreign_keys="Approval.approver_id")


class UserRole(Base):
    __tablename__ = "user_roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    assigned_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    user = relationship("User", back_populates="user_roles", foreign_keys=[user_id])
    role = relationship("Role", back_populates="user_roles")
    assigner = relationship("User", foreign_keys=[assigned_by])

    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)


class RolePermission(Base):
    __tablename__ = "role_permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission_id = Column(Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)

    role = relationship("Role", back_populates="role_permissions")
    permission = relationship("Permission", back_populates="role_permissions")

    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)


# ===========================================================================
# CUSTOMERS (operational, linked to dim_customer for analytics)
# ===========================================================================

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_key = Column(Integer, ForeignKey("dim_customer.customer_key", ondelete="SET NULL"), nullable=True, index=True)
    customer_code = Column(String(20), nullable=False, unique=True, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(200), nullable=False, unique=True, index=True)
    phone = Column(String(30), nullable=True)
    tax_id = Column(String(50), nullable=True)
    status = Column(String(20), default="active", nullable=False)
    segment = Column(String(50), default="Regular", nullable=False)
    total_spent = Column(Float, default=0.0, nullable=False)
    total_orders = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    dim_customer = relationship("DimCustomer")
    addresses = relationship("CustomerAddress", back_populates="customer", cascade="all, delete-orphan")
    erp_orders = relationship("ERPOrder", back_populates="customer")
    creator = relationship("User", foreign_keys=[created_by])


class CustomerAddress(Base):
    __tablename__ = "customer_addresses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    address_type = Column(String(20), default="billing", nullable=False)
    street = Column(String(200), nullable=False)
    city = Column(String(100), nullable=False)
    province = Column(String(100), nullable=False)
    postal_code = Column(String(20), nullable=True)
    country = Column(String(50), default="Philippines", nullable=False)
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    customer = relationship("Customer", back_populates="addresses")


# ===========================================================================
# SUPPLIERS
# ===========================================================================

class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    supplier_code = Column(String(20), nullable=False, unique=True, index=True)
    company_name = Column(String(200), nullable=False, index=True)
    contact_person = Column(String(100), nullable=True)
    email = Column(String(200), nullable=True, index=True)
    phone = Column(String(30), nullable=True)
    address = Column(Text, nullable=True)
    tax_id = Column(String(50), nullable=True)
    status = Column(String(20), default="active", nullable=False)
    credit_terms = Column(String(50), nullable=True)
    total_purchases = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    creator = relationship("User", foreign_keys=[created_by])
    purchase_orders = relationship("PurchaseOrder", back_populates="supplier")


# ===========================================================================
# CATEGORIES & DEPARTMENTS (operational, linked to dim tables)
# ===========================================================================

class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category_key = Column(Integer, ForeignKey("dim_category.category_key", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    dim_category = relationship("DimCategory")
    products = relationship("Product", back_populates="category")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    department_key = Column(Integer, ForeignKey("dim_department.department_key", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    dim_department = relationship("DimDepartment")


# ===========================================================================
# PRODUCTS
# ===========================================================================

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_key = Column(Integer, ForeignKey("dim_product.product_key", ondelete="SET NULL"), nullable=True, index=True)
    sku = Column(String(50), nullable=False, unique=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    unit_cost = Column(Float, default=0.0, nullable=False)
    selling_price = Column(Float, default=0.0, nullable=False)
    current_stock = Column(Integer, default=0, nullable=False)
    min_stock_level = Column(Integer, default=0, nullable=False)
    max_stock_level = Column(Integer, default=0, nullable=False)
    reorder_point = Column(Integer, default=0, nullable=False)
    reorder_quantity = Column(Integer, default=0, nullable=False)
    status = Column(String(20), default="active", nullable=False)
    track_inventory = Column(Boolean, default=True, nullable=False)
    image_url = Column(String(500), nullable=True)
    weight = Column(Float, nullable=True)
    dimensions = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    category = relationship("Category", back_populates="products")
    department = relationship("Department")
    dim_product = relationship("DimProduct")
    creator = relationship("User", foreign_keys=[created_by])
    inventory = relationship("Inventory", back_populates="product", uselist=False, cascade="all, delete-orphan")
    inventory_movements = relationship("InventoryMovement", back_populates="product")
    order_items = relationship("ERPOrderItem", back_populates="product")
    purchase_order_items = relationship("PurchaseOrderItem", back_populates="product")


# ===========================================================================
# INVENTORY & STOCK MOVEMENTS
# ===========================================================================

class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, unique=True)
    quantity_on_hand = Column(Integer, default=0, nullable=False)
    quantity_reserved = Column(Integer, default=0, nullable=False)
    quantity_available = Column(Integer, default=0, nullable=False)
    last_stock_in = Column(DateTime, nullable=True)
    last_stock_out = Column(DateTime, nullable=True)
    last_counted_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    product = relationship("Product", back_populates="inventory")
    movements = relationship("InventoryMovement", back_populates="inventory", cascade="all, delete-orphan")


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    inventory_id = Column(Integer, ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    movement_type = Column(String(30), nullable=False, index=True)
    reference_type = Column(String(30), nullable=True, index=True)
    reference_id = Column(Integer, nullable=True, index=True)
    quantity_change = Column(Integer, nullable=False)
    quantity_before = Column(Integer, nullable=False)
    quantity_after = Column(Integer, nullable=False)
    unit_cost = Column(Float, default=0.0, nullable=False)
    total_cost = Column(Float, default=0.0, nullable=False)
    notes = Column(Text, nullable=True)
    movement_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    inventory = relationship("Inventory", back_populates="movements")
    product = relationship("Product", back_populates="inventory_movements")
    creator = relationship("User", back_populates="inventory_movements", foreign_keys=[created_by])


# ===========================================================================
# PURCHASE ORDERS
# ===========================================================================

class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    po_number = Column(String(30), nullable=False, unique=True, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=False, index=True)
    status = Column(String(30), default="draft", nullable=False, index=True)
    order_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    expected_delivery = Column(DateTime, nullable=True)
    received_date = Column(DateTime, nullable=True)
    subtotal = Column(Float, default=0.0, nullable=False)
    tax_amount = Column(Float, default=0.0, nullable=False)
    shipping_amount = Column(Float, default=0.0, nullable=False)
    total_amount = Column(Float, default=0.0, nullable=False)
    notes = Column(Text, nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    supplier = relationship("Supplier", back_populates="purchase_orders")
    approver = relationship("User", foreign_keys=[approved_by])
    creator = relationship("User", back_populates="purchase_orders", foreign_keys=[created_by])
    items = relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan")
    approvals = relationship(
        "Approval",
        primaryjoin="and_(foreign(PurchaseOrder.id) == Approval.reference_id, Approval.reference_type == 'purchase_order')",
        viewonly=True,
    )


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity_ordered = Column(Integer, nullable=False)
    quantity_received = Column(Integer, default=0, nullable=False)
    unit_cost = Column(Float, default=0.0, nullable=False)
    line_total = Column(Float, default=0.0, nullable=False)
    notes = Column(Text, nullable=True)

    purchase_order = relationship("PurchaseOrder", back_populates="items")
    product = relationship("Product", back_populates="purchase_order_items")


# ===========================================================================
# ORDERS (operational - linked to original orders table for analytics)
# ===========================================================================

class ERPOrder(Base):
    __tablename__ = "erp_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_number = Column(String(30), nullable=False, unique=True, index=True)
    legacy_order_id = Column(Integer, ForeignKey("dim_orders.order_id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False, index=True)
    status = Column(String(30), default="pending", nullable=False, index=True)
    order_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    required_date = Column(DateTime, nullable=True)
    shipped_date = Column(DateTime, nullable=True)
    delivered_date = Column(DateTime, nullable=True)
    subtotal = Column(Float, default=0.0, nullable=False)
    discount_amount = Column(Float, default=0.0, nullable=False)
    tax_amount = Column(Float, default=0.0, nullable=False)
    shipping_amount = Column(Float, default=0.0, nullable=False)
    total_amount = Column(Float, default=0.0, nullable=False)
    currency = Column(String(10), default="PHP", nullable=False)
    notes = Column(Text, nullable=True)
    shipping_address = Column(Text, nullable=True)
    billing_address = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    legacy_order = relationship("DimOrders", foreign_keys=[legacy_order_id])
    customer = relationship("Customer", back_populates="erp_orders")
    user = relationship("User", back_populates="erp_orders")
    items = relationship("ERPOrderItem", back_populates="order", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="order")
    refunds = relationship("Refund", back_populates="order")


class ERPOrderItem(Base):
    __tablename__ = "erp_order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("erp_orders.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, default=0.0, nullable=False)
    discount_amount = Column(Float, default=0.0, nullable=False)
    tax_amount = Column(Float, default=0.0, nullable=False)
    line_total = Column(Float, default=0.0, nullable=False)
    notes = Column(Text, nullable=True)

    order = relationship("ERPOrder", back_populates="items")
    product = relationship("Product", back_populates="order_items")


# ===========================================================================
# PAYMENTS
# ===========================================================================

class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    payment_number = Column(String(30), nullable=False, unique=True, index=True)
    order_id = Column(Integer, ForeignKey("erp_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False)
    payment_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="PHP", nullable=False)
    payment_method = Column(String(50), nullable=False, index=True)
    reference_number = Column(String(100), nullable=True)
    status = Column(String(20), default="completed", nullable=False, index=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    order = relationship("ERPOrder", back_populates="payments")
    customer = relationship("Customer")
    user = relationship("User", back_populates="payments")


# ===========================================================================
# REFUNDS (operational - linked to fact_refunds for analytics)
# ===========================================================================

class Refund(Base):
    __tablename__ = "refunds"

    id = Column(Integer, primary_key=True, autoincrement=True)
    refund_number = Column(String(30), nullable=False, unique=True, index=True)
    order_id = Column(Integer, ForeignKey("erp_orders.id", ondelete="SET NULL"), nullable=False, index=True)
    legacy_refund_id = Column(Integer, ForeignKey("dim_refunds.refund_id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False)
    refund_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="PHP", nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(20), default="pending", nullable=False, index=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    order = relationship("ERPOrder", back_populates="refunds")
    customer = relationship("Customer")
    user = relationship("User", back_populates="refunds", foreign_keys=[user_id])
    approver = relationship("User", foreign_keys=[approved_by])


# ===========================================================================
# EXPENSES
# ===========================================================================

class ExpenseCategory(Base):
    __tablename__ = "expense_categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="active", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    expenses = relationship("Expense", back_populates="category")


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    expense_number = Column(String(30), nullable=False, unique=True, index=True)
    category_id = Column(Integer, ForeignKey("expense_categories.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False, index=True)
    expense_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="PHP", nullable=False)
    description = Column(Text, nullable=False)
    vendor = Column(String(200), nullable=True)
    reference_number = Column(String(100), nullable=True)
    status = Column(String(20), default="pending", nullable=False, index=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    paid_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    category = relationship("ExpenseCategory", back_populates="expenses")
    user = relationship("User", back_populates="expenses", foreign_keys=[user_id])
    approver = relationship("User", foreign_keys=[approved_by])


# ===========================================================================
# REVENUE RECORDS
# ===========================================================================

class RevenueRecord(Base):
    __tablename__ = "revenue_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    period_type = Column(String(20), nullable=False, index=True)
    period_label = Column(String(50), nullable=False, index=True)
    gross_revenue = Column(Float, default=0.0, nullable=False)
    discounts = Column(Float, default=0.0, nullable=False)
    refunds_amount = Column(Float, default=0.0, nullable=False)
    net_revenue = Column(Float, default=0.0, nullable=False)
    cogs = Column(Float, default=0.0, nullable=False)
    gross_profit = Column(Float, default=0.0, nullable=False)
    operating_expenses = Column(Float, default=0.0, nullable=False)
    net_profit = Column(Float, default=0.0, nullable=False)
    total_orders = Column(Integer, default=0, nullable=False)
    total_customers = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("period_type", "period_label", name="uq_revenue_period"),
    )


# ===========================================================================
# INVOICES
# ===========================================================================

class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_number = Column(String(30), nullable=False, unique=True, index=True)
    order_id = Column(Integer, ForeignKey("erp_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=False, index=True)
    invoice_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    due_date = Column(DateTime, nullable=True)
    subtotal = Column(Float, default=0.0, nullable=False)
    tax_amount = Column(Float, default=0.0, nullable=False)
    total_amount = Column(Float, default=0.0, nullable=False)
    amount_paid = Column(Float, default=0.0, nullable=False)
    amount_due = Column(Float, default=0.0, nullable=False)
    status = Column(String(20), default="draft", nullable=False, index=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    order = relationship("ERPOrder")
    customer = relationship("Customer")


# ===========================================================================
# APPROVALS
# ===========================================================================

class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    approval_type = Column(String(50), nullable=False, index=True)
    reference_id = Column(Integer, nullable=False, index=True)
    reference_type = Column(String(50), nullable=False, index=True)
    requested_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    requested_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(String(20), default="pending", nullable=False, index=True)
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    comments = Column(Text, nullable=True)

    requester = relationship("User", back_populates="approvals", foreign_keys=[requested_by])
    approver = relationship("User", back_populates="approvals_given", foreign_keys=[approver_id])
    purchase_order = relationship(
        "PurchaseOrder",
        primaryjoin="and_(foreign(Approval.reference_id) == PurchaseOrder.id, Approval.reference_type == 'purchase_order')",
        viewonly=True,
    )


# ===========================================================================
# NOTIFICATIONS
# ===========================================================================

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String(30), default="info", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    related_type = Column(String(50), nullable=True)
    related_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="notifications")


# ===========================================================================
# AUDIT LOGS
# ===========================================================================

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    username = Column(String(100), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(100), nullable=False, index=True)
    resource_id = Column(Integer, nullable=True, index=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="audit_logs")


# ===========================================================================
# ORIGINAL DIMENSIONAL MODELS (Snowflake Schema - preserved)
# These map to the original dim_* and fact_* tables for analytics.
# ===========================================================================

class DimOrders(Base):
    """Original orders table - preserved for Snowflake analytics."""
    __tablename__ = "dim_orders"
    order_id = Column(Integer, primary_key=True, autoincrement=True)
    customer_key = Column(Integer, ForeignKey("dim_customer.customer_key"), nullable=False)
    payment_channel_key = Column(Integer, ForeignKey("dim_payment_channel.payment_channel_key"), nullable=False)
    order_date = Column(String(10), nullable=False)
    order_status = Column(String(50), nullable=False, default="completed")
    gross_amount = Column(Float, nullable=False, default=0)
    discount_amount = Column(Float, nullable=False, default=0)
    tax_amount = Column(Float, nullable=False, default=0)
    shipping_amount = Column(Float, nullable=False, default=0)
    net_amount = Column(Float, nullable=False, default=0)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    customer = relationship("DimCustomer", back_populates="dim_orders")
    payment_channel = relationship("DimPaymentChannel", back_populates="dim_orders")
    revenue_line = relationship("FactRevenueLine", back_populates="dim_order", uselist=False)
    refunds = relationship("FactRefund", back_populates="dim_order")


class DimDepartment(Base):
    __tablename__ = "dim_department"
    department_key = Column(Integer, primary_key=True, autoincrement=True)
    department_name = Column(String(100), nullable=False, unique=True)
    categories = relationship("DimCategory", back_populates="department")


class DimCategory(Base):
    __tablename__ = "dim_category"
    category_key = Column(Integer, primary_key=True, autoincrement=True)
    category_name = Column(String(100), nullable=False)
    department_key = Column(Integer, ForeignKey("dim_department.department_key"), nullable=False)
    department = relationship("DimDepartment", back_populates="categories")
    products = relationship("DimProduct", back_populates="category")


class DimProduct(Base):
    __tablename__ = "dim_product"
    product_key = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(50), nullable=False, unique=True)
    product_name = Column(String(200), nullable=False)
    category_key = Column(Integer, ForeignKey("dim_category.category_key"), nullable=False)
    department_key = Column(Integer, ForeignKey("dim_department.department_key"), nullable=False)
    unit_cost = Column(Float, nullable=False, default=0)
    selling_price = Column(Float, nullable=False, default=0)
    category = relationship("DimCategory", back_populates="products")
    department = relationship("DimDepartment")
    revenue_lines = relationship("FactRevenueLine", back_populates="product")
    refunds = relationship("FactRefund", back_populates="product")


class DimCustomer(Base):
    __tablename__ = "dim_customer"
    customer_key = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(50), nullable=False, unique=True)
    customer_name = Column(String(200), nullable=False)
    email = Column(String(200), nullable=False, unique=True)
    city = Column(String(100), nullable=False)
    customer_segment = Column(String(50), nullable=False, default="Regular")
    dim_orders = relationship("DimOrders", back_populates="customer")
    revenue_lines = relationship("FactRevenueLine", back_populates="customer")
    refunds = relationship("FactRefund", back_populates="customer")


class DimPaymentChannel(Base):
    __tablename__ = "dim_payment_channel"
    payment_channel_key = Column(Integer, primary_key=True, autoincrement=True)
    channel_name = Column(String(100), nullable=False, unique=True)
    revenue_lines = relationship("FactRevenueLine", back_populates="payment_channel")
    dim_orders = relationship("DimOrders", back_populates="payment_channel")


class DimDate(Base):
    __tablename__ = "dim_date"
    date_key = Column(Integer, primary_key=True)
    full_date = Column(String(10), nullable=False, unique=True)
    day = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    month_name = Column(String(20), nullable=False)
    quarter = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    revenue_lines = relationship("FactRevenueLine", back_populates="date")
    refunds = relationship("FactRefund", back_populates="date")


class FactRevenueLine(Base):
    __tablename__ = "fact_revenue_lines"
    revenue_line_id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("dim_orders.order_id"), nullable=False)
    date_key = Column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    customer_key = Column(Integer, ForeignKey("dim_customer.customer_key"), nullable=False)
    product_key = Column(Integer, ForeignKey("dim_product.product_key"), nullable=False)
    payment_channel_key = Column(Integer, ForeignKey("dim_payment_channel.payment_channel_key"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False, default=0)
    gross_amount = Column(Float, nullable=False, default=0)
    discount_amount = Column(Float, nullable=False, default=0)
    tax_amount = Column(Float, nullable=False, default=0)
    shipping_amount = Column(Float, nullable=False, default=0)
    net_amount = Column(Float, nullable=False, default=0)
    order_status = Column(String(50), nullable=False, default="completed")
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    dim_order = relationship("DimOrders", back_populates="revenue_line")
    date = relationship("DimDate", back_populates="revenue_lines")
    customer = relationship("DimCustomer", back_populates="revenue_lines")
    product = relationship("DimProduct", back_populates="revenue_lines")
    payment_channel = relationship("DimPaymentChannel", back_populates="revenue_lines")
    refunds = relationship("FactRefund", back_populates="revenue_line")


class FactRefund(Base):
    __tablename__ = "dim_refunds"
    refund_id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("dim_orders.order_id"), nullable=False)
    revenue_line_id = Column(Integer, ForeignKey("fact_revenue_lines.revenue_line_id"), nullable=False)
    date_key = Column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    customer_key = Column(Integer, ForeignKey("dim_customer.customer_key"), nullable=False)
    product_key = Column(Integer, ForeignKey("dim_product.product_key"), nullable=False)
    refund_amount = Column(Float, nullable=False, default=0)
    refund_reason = Column(Text, nullable=False)
    refund_status = Column(String(50), nullable=False, default="approved")
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    dim_order = relationship("DimOrders", back_populates="refunds")
    revenue_line = relationship("FactRevenueLine", back_populates="refunds")
    date = relationship("DimDate", back_populates="refunds")
    customer = relationship("DimCustomer", back_populates="refunds")
    product = relationship("DimProduct", back_populates="refunds")


# ===========================================================================
# INDEXES FOR PERFORMANCE
# ===========================================================================

Index("idx_erp_orders_customer", ERPOrder.customer_id)
Index("idx_erp_orders_status", ERPOrder.status)
Index("idx_erp_orders_date", ERPOrder.order_date)
Index("idx_erp_order_items_order", ERPOrderItem.order_id)
Index("idx_payment_order", Payment.order_id)
Index("idx_refund_order", Refund.order_id)
Index("idx_inventory_product", Inventory.product_id)
Index("idx_inventory_movement_date", InventoryMovement.movement_date)
Index("idx_purchase_order_supplier", PurchaseOrder.supplier_id)
Index("idx_purchase_order_status", PurchaseOrder.status)
Index("idx_expense_category", Expense.category_id)
Index("idx_expense_date", Expense.expense_date)
Index("idx_audit_logs_created", AuditLog.created_at)
Index("idx_audit_logs_user", AuditLog.user_id)
