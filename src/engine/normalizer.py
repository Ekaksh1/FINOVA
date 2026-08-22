from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Any, List, Optional

from config.settings import Settings
from src.models.schemas import (
    Transaction,
    Customer,
    Merchant,
    Invoice,
    Payment,
    Refund,
    Settlement,
    Account,
    PaymentMethodInfo,
    TransactionStatus,
    PaymentMethod,
    Currency,
)


class DataNormalizer:
    @staticmethod
    def normalize_timestamp(timestamp: Any) -> Optional[datetime]:
        if timestamp is None:
            return None
        if isinstance(timestamp, datetime):
            if timestamp.tzinfo is None:
                return timestamp.replace(tzinfo=timezone.utc)
            return timestamp
        if isinstance(timestamp, str):
            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    return dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                return None
        return None

    @staticmethod
    def normalize_amount(amount: Any) -> Optional[Decimal]:
        if amount is None:
            return None
        try:
            return Decimal(str(amount))
        except Exception:
            return None

    @staticmethod
    def normalize_string(value: Any) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip()

    @staticmethod
    def normalize_currency(currency: Any) -> Currency:
        if currency is None:
            return Currency.INR
        try:
            return Currency(str(currency).upper())
        except ValueError:
            return Currency.INR

    @staticmethod
    def normalize_transaction_status(status: Any) -> TransactionStatus:
        if status is None:
            return TransactionStatus.PENDING
        try:
            return TransactionStatus(str(status).lower())
        except ValueError:
            return TransactionStatus.PENDING

    @staticmethod
    def normalize_payment_method(method: Any) -> PaymentMethod:
        if method is None:
            return PaymentMethod.CASH
        try:
            return PaymentMethod(str(method).lower())
        except ValueError:
            return PaymentMethod.CASH

    @classmethod
    def normalize_record(cls, record: Dict[str, Any]) -> Dict[str, Any]:
        normalized = {}
        for key, value in record.items():
            if key in ["timestamp", "account_creation_date", "issue_date", "due_date", "payment_date", "refund_date", "settlement_date", "created_at"]:
                normalized[key] = cls.normalize_timestamp(value)
            elif key in ["amount", "balance", "fees"]:
                normalized[key] = cls.normalize_amount(value)
            elif key in ["currency"]:
                normalized[key] = cls.normalize_currency(value)
            elif key in ["status"] and "transaction" in record.get("_type", ""):
                normalized[key] = cls.normalize_transaction_status(value)
            elif key in ["payment_method", "method_type"]:
                normalized[key] = cls.normalize_payment_method(value)
            elif isinstance(value, str):
                normalized[key] = cls.normalize_string(value)
            else:
                normalized[key] = value
        return normalized

    @classmethod
    def normalize_transactions(cls, transactions: List[Transaction]) -> List[Transaction]:
        normalized = []
        for txn in transactions:
            normalized.append(Transaction(
                transaction_id=txn.transaction_id,
                customer_id=txn.customer_id,
                merchant_id=txn.merchant_id,
                amount=txn.amount,
                currency=txn.currency,
                timestamp=txn.timestamp if txn.timestamp.tzinfo else txn.timestamp.replace(tzinfo=timezone.utc),
                payment_method=txn.payment_method,
                status=txn.status,
                invoice_id=txn.invoice_id,
                settlement_id=txn.settlement_id,
                refund_status=txn.refund_status,
                fees=txn.fees,
                location=txn.location,
                device_info=txn.device_info,
                metadata=txn.metadata,
            ))
        return normalized

    @classmethod
    def normalize_customers(cls, customers: List[Customer]) -> List[Customer]:
        normalized = []
        for customer in customers:
            normalized.append(Customer(
                customer_id=customer.customer_id,
                name=customer.name,
                email=customer.email,
                phone=customer.phone,
                location=customer.location,
                kyc_status=customer.kyc_status,
                account_creation_date=customer.account_creation_date if customer.account_creation_date.tzinfo else customer.account_creation_date.replace(tzinfo=timezone.utc),
                risk_profile=customer.risk_profile,
                metadata=customer.metadata,
            ))
        return normalized

    @classmethod
    def normalize_merchants(cls, merchants: List[Merchant]) -> List[Merchant]:
        return merchants

    @classmethod
    def normalize_invoices(cls, invoices: List[Invoice]) -> List[Invoice]:
        normalized = []
        for invoice in invoices:
            normalized.append(Invoice(
                invoice_id=invoice.invoice_id,
                transaction_id=invoice.transaction_id,
                amount=invoice.amount,
                currency=invoice.currency,
                issue_date=invoice.issue_date if invoice.issue_date.tzinfo else invoice.issue_date.replace(tzinfo=timezone.utc),
                due_date=invoice.due_date if invoice.due_date.tzinfo else invoice.due_date.replace(tzinfo=timezone.utc),
                status=invoice.status,
                metadata=invoice.metadata,
            ))
        return normalized

    @classmethod
    def normalize_payments(cls, payments: List[Payment]) -> List[Payment]:
        normalized = []
        for payment in payments:
            normalized.append(Payment(
                payment_id=payment.payment_id,
                transaction_id=payment.transaction_id,
                amount=payment.amount,
                currency=payment.currency,
                payment_date=payment.payment_date if payment.payment_date.tzinfo else payment.payment_date.replace(tzinfo=timezone.utc),
                payment_method=payment.payment_method,
                status=payment.status,
                metadata=payment.metadata,
            ))
        return normalized

    @classmethod
    def normalize_refunds(cls, refunds: List[Refund]) -> List[Refund]:
        normalized = []
        for refund in refunds:
            normalized.append(Refund(
                refund_id=refund.refund_id,
                transaction_id=refund.transaction_id,
                amount=refund.amount,
                currency=refund.currency,
                refund_date=refund.refund_date if refund.refund_date.tzinfo else refund.refund_date.replace(tzinfo=timezone.utc),
                reason=refund.reason,
                status=refund.status,
                metadata=refund.metadata,
            ))
        return normalized

    @classmethod
    def normalize_settlements(cls, settlements: List[Settlement]) -> List[Settlement]:
        normalized = []
        for settlement in settlements:
            normalized.append(Settlement(
                settlement_id=settlement.settlement_id,
                merchant_id=settlement.merchant_id,
                amount=settlement.amount,
                currency=settlement.currency,
                settlement_date=settlement.settlement_date if settlement.settlement_date.tzinfo else settlement.settlement_date.replace(tzinfo=timezone.utc),
                status=settlement.status,
                transaction_ids=settlement.transaction_ids,
                fees=settlement.fees,
                metadata=settlement.metadata,
            ))
        return normalized

    @classmethod
    def normalize_accounts(cls, accounts: List[Account]) -> List[Account]:
        normalized = []
        for account in accounts:
            normalized.append(Account(
                account_id=account.account_id,
                customer_id=account.customer_id,
                account_type=account.account_type,
                balance=account.balance,
                currency=account.currency,
                created_at=account.created_at if account.created_at.tzinfo else account.created_at.replace(tzinfo=timezone.utc),
                status=account.status,
                metadata=account.metadata,
            ))
        return normalized

    @classmethod
    def normalize_payment_methods(cls, payment_methods: List[PaymentMethodInfo]) -> List[PaymentMethodInfo]:
        normalized = []
        for pm in payment_methods:
            normalized.append(PaymentMethodInfo(
                method_id=pm.method_id,
                customer_id=pm.customer_id,
                method_type=pm.method_type,
                last_four=pm.last_four,
                is_active=pm.is_active,
                created_at=pm.created_at if pm.created_at.tzinfo else pm.created_at.replace(tzinfo=timezone.utc),
                metadata=pm.metadata,
            ))
        return normalized
