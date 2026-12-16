"""Pydantic schemas for request/response validation.

Covers authentication, RBAC, and all ERP business modules.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, condecimal, constr, EmailStr, validator


# ===========================================================================
# AUTHENTICATION SCHEMAS
# ===========================================================================

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenData(BaseModel):
    username: Optional[str] = None
    user_id: Optional[int] = None


class UserLogin(BaseModel):
    username: str = Field(..., min_length=1, description="Username or email")
    password: str = Field(..., min_length=1)


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    role_ids: List[int] = Field(default_factory=list)


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    is_active: bool
    is_superuser: bool
    email_verified: bool
    roles: List[str] = []
    permissions: List[str] = []
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    is_active: bool = True
    is_superuser: bool = False
    role_ids: List[int] = Field(default_factory=list)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, max_length=200)
    is_active: Optional[bool] = None
    is_superuser: Optional[bool] = None
    role_ids: Optional[List[int]] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


# ===========================================================================
# ROLE & PERMISSION SCHEMAS
# ===========================================================================

class RoleBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    display_name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    is_system: bool = False


class RoleCreate(RoleBase):
    permission_ids: List[int] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    is_system: Optional[bool] = None
    permission_ids: Optional[List[int]] = None


class RoleOut(RoleBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PermissionBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    display_name: str = Field(..., min_length=1, max_length=150)
    resource: str = Field(..., min_length=1, max_length=50)
    action: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None


class PermissionCreate(PermissionBase):
    pass


class PermissionOut(PermissionBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# CUSTOMER SCHEMAS
# ===========================================================================

class CustomerAddressBase(BaseModel):
    address_type: str = Field(default="billing", max_length=20)
    street: str = Field(..., min_length=1, max_length=200)
    city: str = Field(..., min_length=1, max_length=100)
    province: str = Field(..., min_length=1, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: str = Field(default="Philippines", max_length=50)
    is_default: bool = False


class CustomerAddressOut(CustomerAddressBase):
    id: int
    customer_id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CustomerBase(BaseModel):
    customer_code: str = Field(..., min_length=1, max_length=20)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=30)
    tax_id: Optional[str] = Field(None, max_length=50)
    status: str = Field(default="active", max_length=20)
    segment: str = Field(default="Regular", max_length=50)


class CustomerCreate(CustomerBase):
    password: Optional[str] = Field(None, min_length=8, max_length=128)
    addresses: List[CustomerAddressBase] = Field(default_factory=list)


class CustomerUpdate(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=30)
    tax_id: Optional[str] = Field(None, max_length=50)
    status: Optional[str] = Field(None, max_length=20)
    segment: Optional[str] = Field(None, max_length=50)


class CustomerOut(CustomerBase):
    id: int
    total_spent: float
    total_orders: int
    addresses: List[CustomerAddressOut] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# SUPPLIER SCHEMAS
# ===========================================================================

class SupplierBase(BaseModel):
    supplier_code: str = Field(..., min_length=1, max_length=20)
    company_name: str = Field(..., min_length=1, max_length=200)
    contact_person: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=30)
    address: Optional[str] = None
    tax_id: Optional[str] = Field(None, max_length=50)
    status: str = Field(default="active", max_length=20)
    credit_terms: Optional[str] = Field(None, max_length=50)


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    company_name: Optional[str] = Field(None, max_length=200)
    contact_person: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=30)
    address: Optional[str] = None
    tax_id: Optional[str] = Field(None, max_length=50)
    status: Optional[str] = Field(None, max_length=20)
    credit_terms: Optional[str] = Field(None, max_length=50)


class SupplierOut(SupplierBase):
    id: int
    total_purchases: float
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# CATEGORY & DEPARTMENT SCHEMAS
# ===========================================================================

class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    status: str = Field(default="active", max_length=20)


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    status: Optional[str] = Field(None, max_length=20)


class CategoryOut(CategoryBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DepartmentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    status: str = Field(default="active", max_length=20)


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    status: Optional[str] = Field(None, max_length=20)


class DepartmentOut(DepartmentBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# PRODUCT SCHEMAS
# ===========================================================================

class ProductBase(BaseModel):
    sku: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    category_id: Optional[int] = Field(None, gt=0)
    department_id: Optional[int] = Field(None, gt=0)
    unit_cost: condecimal(ge=0) = Field(default=0)
    selling_price: condecimal(ge=0) = Field(default=0)
    current_stock: int = Field(default=0, ge=0)
    min_stock_level: int = Field(default=0, ge=0)
    max_stock_level: int = Field(default=0, ge=0)
    reorder_point: int = Field(default=0, ge=0)
    reorder_quantity: int = Field(default=0, ge=0)
    status: str = Field(default="active", max_length=20)
    track_inventory: bool = True
    image_url: Optional[str] = Field(None, max_length=500)
    weight: Optional[condecimal(ge=0)] = None
    dimensions: Optional[str] = Field(None, max_length=100)


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    category_id: Optional[int] = Field(None, gt=0)
    department_id: Optional[int] = Field(None, gt=0)
    unit_cost: Optional[condecimal(ge=0)] = None
    selling_price: Optional[condecimal(ge=0)] = None
    min_stock_level: Optional[int] = Field(None, ge=0)
    max_stock_level: Optional[int] = Field(None, ge=0)
    reorder_point: Optional[int] = Field(None, ge=0)
    reorder_quantity: Optional[int] = Field(None, ge=0)
    status: Optional[str] = Field(None, max_length=20)
    track_inventory: Optional[bool] = None
    image_url: Optional[str] = Field(None, max_length=500)


class ProductOut(ProductBase):
    id: int
    quantity_available: int
    is_low_stock: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# INVENTORY SCHEMAS
# ===========================================================================

class InventoryOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    quantity_on_hand: int
    quantity_reserved: int
    quantity_available: int
    is_low_stock: bool
    last_stock_in: Optional[datetime] = None
    last_stock_out: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class InventoryMovementBase(BaseModel):
    product_id: int = Field(..., gt=0)
    movement_type: str = Field(..., max_length=30)
    reference_type: Optional[str] = Field(None, max_length=30)
    reference_id: Optional[int] = Field(None, gt=0)
    quantity_change: int
    unit_cost: condecimal(ge=0) = Field(default=0)
    notes: Optional[str] = None


class InventoryMovementCreate(InventoryMovementBase):
    pass


class InventoryMovementOut(InventoryMovementBase):
    id: int
    inventory_id: int
    quantity_before: int
    quantity_after: int
    total_cost: float
    movement_date: Optional[datetime] = None
    created_by_name: Optional[str] = None

    class Config:
        from_attributes = True


class StockAdjustment(BaseModel):
    product_id: int = Field(..., gt=0)
    new_quantity: int = Field(..., ge=0)
    reason: str = Field(..., min_length=1, max_length=500)
    unit_cost: condecimal(ge=0) = Field(default=0)


# ===========================================================================
# PURCHASE ORDER SCHEMAS
# ===========================================================================

class PurchaseOrderItemBase(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity_ordered: int = Field(..., gt=0)
    unit_cost: condecimal(ge=0) = Field(default=0)
    notes: Optional[str] = None


class PurchaseOrderItemCreate(PurchaseOrderItemBase):
    pass


class PurchaseOrderItemOut(PurchaseOrderItemBase):
    id: int
    purchase_order_id: int
    quantity_received: int
    line_total: float
    product_name: str
    product_sku: str

    class Config:
        from_attributes = True


class PurchaseOrderBase(BaseModel):
    supplier_id: int = Field(..., gt=0)
    expected_delivery: Optional[datetime] = None
    notes: Optional[str] = None


class PurchaseOrderCreate(PurchaseOrderBase):
    items: List[PurchaseOrderItemCreate] = Field(..., min_items=1)


class PurchaseOrderUpdate(BaseModel):
    expected_delivery: Optional[datetime] = None
    notes: Optional[str] = None


class PurchaseOrderOut(PurchaseOrderBase):
    id: int
    po_number: str
    status: str
    order_date: Optional[datetime] = None
    received_date: Optional[datetime] = None
    subtotal: float
    tax_amount: float
    shipping_amount: float
    total_amount: float
    approved_by_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    supplier_name: str
    items: List[PurchaseOrderItemOut] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PurchaseOrderReceive(BaseModel):
    items: List[dict]  # {purchase_order_item_id: quantity_received}


# ===========================================================================
# ORDER SCHEMAS
# ===========================================================================

class ERPOrderItemBase(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)
    unit_price: condecimal(ge=0) = Field(default=0)
    discount_amount: condecimal(ge=0) = Field(default=0)
    tax_amount: condecimal(ge=0) = Field(default=0)
    notes: Optional[str] = None


class ERPOrderItemCreate(ERPOrderItemBase):
    pass


class ERPOrderItemOut(ERPOrderItemBase):
    id: int
    order_id: int
    line_total: float
    product_name: str
    product_sku: str

    class Config:
        from_attributes = True


class ERPOrderBase(BaseModel):
    customer_id: int = Field(..., gt=0)
    required_date: Optional[datetime] = None
    status: str = Field(default="pending", max_length=30)
    notes: Optional[str] = None
    shipping_address: Optional[str] = None
    billing_address: Optional[str] = None


class ERPOrderCreate(ERPOrderBase):
    items: List[ERPOrderItemCreate] = Field(..., min_items=1)


class ERPOrderUpdate(BaseModel):
    status: Optional[str] = Field(None, max_length=30)
    notes: Optional[str] = None
    required_date: Optional[datetime] = None


class ERPOrderOut(ERPOrderBase):
    id: int
    order_number: str
    order_date: Optional[datetime] = None
    subtotal: float
    discount_amount: float
    tax_amount: float
    shipping_amount: float
    total_amount: float
    currency: str
    customer_name: str
    created_by_name: str
    items: List[ERPOrderItemOut] = []
    payments: List[dict] = []
    refunds: List[dict] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# PAYMENT SCHEMAS
# ===========================================================================

class PaymentBase(BaseModel):
    order_id: Optional[int] = Field(None, gt=0)
    customer_id: Optional[int] = Field(None, gt=0)
    amount: condecimal(gt=0)
    payment_method: str = Field(..., max_length=50)
    reference_number: Optional[str] = Field(None, max_length=100)
    status: str = Field(default="completed", max_length=20)
    notes: Optional[str] = None


class PaymentCreate(PaymentBase):
    pass


class PaymentOut(PaymentBase):
    id: int
    payment_number: str
    payment_date: Optional[datetime] = None
    currency: str
    order_number: Optional[str] = None
    customer_name: Optional[str] = None
    created_by_name: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# REFUND SCHEMAS
# ===========================================================================

class RefundBase(BaseModel):
    order_id: int = Field(..., gt=0)
    amount: condecimal(gt=0)
    reason: str = Field(..., min_length=1, max_length=500)
    status: str = Field(default="pending", max_length=20)
    notes: Optional[str] = None


class RefundCreate(RefundBase):
    pass


class RefundOut(RefundBase):
    id: int
    refund_number: str
    refund_date: Optional[datetime] = None
    currency: str
    order_number: Optional[str] = None
    customer_name: Optional[str] = None
    created_by_name: str
    approved_by_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RefundApprove(BaseModel):
    status: str = Field(..., max_length=20)  # approved or rejected
    notes: Optional[str] = None


# ===========================================================================
# EXPENSE SCHEMAS
# ===========================================================================

class ExpenseCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    status: str = Field(default="active", max_length=20)


class ExpenseCategoryCreate(ExpenseCategoryBase):
    pass


class ExpenseCategoryOut(ExpenseCategoryBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ExpenseBase(BaseModel):
    category_id: int = Field(..., gt=0)
    expense_date: Optional[datetime] = None
    amount: condecimal(gt=0)
    description: str = Field(..., min_length=1, max_length=1000)
    vendor: Optional[str] = Field(None, max_length=200)
    reference_number: Optional[str] = Field(None, max_length=100)
    status: str = Field(default="pending", max_length=20)
    notes: Optional[str] = None


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    category_id: Optional[int] = Field(None, gt=0)
    expense_date: Optional[datetime] = None
    amount: Optional[condecimal(gt=0)] = None
    description: Optional[str] = Field(None, min_length=1, max_length=1000)
    vendor: Optional[str] = Field(None, max_length=200)
    reference_number: Optional[str] = Field(None, max_length=100)
    status: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = None


class ExpenseOut(ExpenseBase):
    id: int
    expense_number: str
    currency: str
    category_name: str
    created_by_name: str
    approved_by_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    paid_date: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# ANALYTICS / DASHBOARD SCHEMAS
# ===========================================================================

class KPIDashboardOut(BaseModel):
    total_revenue: float
    gross_revenue: float
    net_revenue: float
    gross_profit: float
    net_profit: float
    total_expenses: float
    total_orders: int
    total_customers: int
    total_products: int
    inventory_value: float
    total_refunds: float
    average_order_value: float
    profit_margin: float
    sales_growth: float


class RevenueTrendPoint(BaseModel):
    date: str
    revenue: float


class ProfitExpensePoint(BaseModel):
    date: str
    profit: float
    expenses: float


class RevenueByCategory(BaseModel):
    category: str
    revenue: float
    orders: int


class RevenueByChannel(BaseModel):
    channel: str
    revenue: float
    orders: int


class OrderStatusDistribution(BaseModel):
    status: str
    count: int


class TopProduct(BaseModel):
    product_name: str
    sku: str
    quantity_sold: int
    revenue: float


class AnalyticsFilters(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    category: Optional[str] = None
    channel: Optional[str] = None


# ===========================================================================
# AUDIT LOG SCHEMAS
# ===========================================================================

class AuditLogOut(BaseModel):
    id: int
    username: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[int] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================================
# NOTIFICATION SCHEMAS
# ===========================================================================

class NotificationOut(BaseModel):
    id: int
    title: str
    message: str
    type: str
    is_read: bool
    related_type: Optional[str] = None
    related_id: Optional[int] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class NotificationMarkRead(BaseModel):
    notification_ids: List[int]


# ===========================================================================
# APPROVAL SCHEMAS
# ===========================================================================

class ApprovalBase(BaseModel):
    approval_type: str = Field(..., max_length=50)
    reference_id: int = Field(..., gt=0)
    reference_type: str = Field(..., max_length=50)


class ApprovalOut(ApprovalBase):
    id: int
    status: str
    requested_by_name: str
    requested_at: Optional[datetime] = None
    approver_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    comments: Optional[str] = None

    class Config:
        from_attributes = True


class ApprovalAction(BaseModel):
    status: str = Field(..., max_length=20)  # approved or rejected
    comments: Optional[str] = None


# ===========================================================================
# DIMENSION / LOOKUP SCHEMAS (preserved for backwards compat)
# ===========================================================================

class DimensionOption(BaseModel):
    key: int
    name: str


class DimensionsResponse(BaseModel):
    departments: List[DimensionOption]
    categories: List[DimensionOption]
    products: List[DimensionOption]
    customers: List[DimensionOption]
    payment_channels: List[DimensionOption]
