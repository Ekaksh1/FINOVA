from pydantic import BaseModel, Field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional, List, Dict, Any


class TransactionStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class PaymentMethod(str, Enum):
    CREDIT_CARD = "credit_card"
    DEBIT_CARD = "debit_card"
    UPI = "upi"
    NET_BANKING = "net_banking"
    WALLET = "wallet"
    CASH = "cash"


class Currency(str, Enum):
    INR = "INR"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


class Customer(BaseModel):
    customer_id: str
    tenant_id: str = "default_tenant"
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    kyc_status: str = "verified"
    account_creation_date: datetime
    risk_profile: str = "low"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Merchant(BaseModel):
    merchant_id: str
    tenant_id: str = "default_tenant"
    name: str
    category: str
    location: Optional[str] = None
    mcc_code: Optional[str] = None
    settlement_account: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Transaction(BaseModel):
    transaction_id: str
    tenant_id: str = "default_tenant"
    customer_id: str
    merchant_id: str
    amount: Decimal = Field(gt=0)
    currency: Currency = Currency.INR
    timestamp: datetime
    payment_method: PaymentMethod
    status: TransactionStatus
    invoice_id: Optional[str] = None
    settlement_id: Optional[str] = None
    refund_status: Optional[str] = None
    fees: Decimal = Field(default=Decimal("0.00"))
    location: Optional[str] = None
    device_info: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Invoice(BaseModel):
    invoice_id: str
    tenant_id: str = "default_tenant"
    transaction_id: str
    amount: Decimal = Field(gt=0)
    currency: Currency = Currency.INR
    issue_date: datetime
    due_date: datetime
    status: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Payment(BaseModel):
    payment_id: str
    tenant_id: str = "default_tenant"
    transaction_id: str
    amount: Decimal = Field(gt=0)
    currency: Currency = Currency.INR
    payment_date: datetime
    payment_method: PaymentMethod
    status: TransactionStatus
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Refund(BaseModel):
    refund_id: str
    tenant_id: str = "default_tenant"
    transaction_id: str
    amount: Decimal = Field(gt=0)
    currency: Currency = Currency.INR
    refund_date: datetime
    reason: Optional[str] = None
    status: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Settlement(BaseModel):
    settlement_id: str
    tenant_id: str = "default_tenant"
    merchant_id: str
    amount: Decimal = Field(gt=0)
    currency: Currency = Currency.INR
    settlement_date: datetime
    status: str
    transaction_ids: List[str] = Field(default_factory=list)
    fees: Decimal = Field(default=Decimal("0.00"))
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Account(BaseModel):
    account_id: str
    tenant_id: str = "default_tenant"
    customer_id: str
    account_type: str
    balance: Decimal
    currency: Currency = Currency.INR
    created_at: datetime
    status: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PaymentMethodInfo(BaseModel):
    method_id: str
    tenant_id: str = "default_tenant"
    customer_id: str
    method_type: PaymentMethod
    last_four: Optional[str] = None
    is_active: bool = True
    created_at: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)
