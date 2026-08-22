import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Any, Optional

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


class DataValidator:
    REQUIRED_TRANSACTION_FIELDS = ["transaction_id", "customer_id", "merchant_id", "amount", "timestamp", "status"]
    REQUIRED_CUSTOMER_FIELDS = ["customer_id", "name", "account_creation_date"]
    REQUIRED_MERCHANT_FIELDS = ["merchant_id", "name", "category"]

    EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
    PHONE_REGEX = re.compile(r"^\+?[1-9]\d{9,14}$")

    @classmethod
    def validate_transaction(cls, record: Dict[str, Any]) -> List[str]:
        errors = []
        for field in cls.REQUIRED_TRANSACTION_FIELDS:
            if field not in record or record[field] is None or (isinstance(record[field], str) and record[field].strip() == ""):
                errors.append(f"Missing required field: {field}")

        if "amount" in record:
            try:
                amount = Decimal(str(record["amount"]))
                if amount <= 0:
                    errors.append("Amount must be positive")
            except (InvalidOperation, ValueError):
                errors.append(f"Invalid amount value: {record['amount']}")

        if "timestamp" in record:
            if isinstance(record["timestamp"], str):
                try:
                    datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))
                except ValueError:
                    errors.append(f"Invalid timestamp format: {record['timestamp']}")

        if "status" in record:
            try:
                TransactionStatus(record["status"])
            except ValueError:
                errors.append(f"Invalid transaction status: {record['status']}")

        if "payment_method" in record:
            try:
                PaymentMethod(record["payment_method"])
            except ValueError:
                errors.append(f"Invalid payment method: {record['payment_method']}")

        if "currency" in record:
            try:
                Currency(record["currency"])
            except ValueError:
                errors.append(f"Invalid currency: {record['currency']}")

        return errors

    @classmethod
    def validate_customer(cls, record: Dict[str, Any]) -> List[str]:
        errors = []
        for field in cls.REQUIRED_CUSTOMER_FIELDS:
            if field not in record or record[field] is None or (isinstance(record[field], str) and record[field].strip() == ""):
                errors.append(f"Missing required field: {field}")

        if "email" in record and record["email"]:
            if not cls.EMAIL_REGEX.match(record["email"]):
                errors.append(f"Invalid email format: {record['email']}")

        if "phone" in record and record["phone"]:
            if not cls.PHONE_REGEX.match(record["phone"]):
                errors.append(f"Invalid phone format: {record['phone']}")

        return errors

    @classmethod
    def validate_merchant(cls, record: Dict[str, Any]) -> List[str]:
        errors = []
        for field in cls.REQUIRED_MERCHANT_FIELDS:
            if field not in record or record[field] is None or (isinstance(record[field], str) and record[field].strip() == ""):
                errors.append(f"Missing required field: {field}")
        return errors

    @classmethod
    def validate_schema(cls, record: Dict[str, Any], record_type: str) -> List[str]:
        validators = {
            "transaction": cls.validate_transaction,
            "customer": cls.validate_customer,
            "merchant": cls.validate_merchant,
        }
        validator = validators.get(record_type)
        if validator is None:
            return [f"Unknown record type: {record_type}"]
        return validator(record)

    @classmethod
    def detect_missing_values(cls, record: Dict[str, Any], required_fields: List[str]) -> List[str]:
        missing = []
        for field in required_fields:
            if field not in record or record[field] is None:
                missing.append(field)
            elif isinstance(record[field], str) and record[field].strip() == "":
                missing.append(field)
        return missing

    @classmethod
    def validate_transactions(cls, transactions: List[Transaction]) -> Dict[str, List[str]]:
        validation_results = {}
        for txn in transactions:
            errors = cls.validate_transaction(txn.model_dump())
            if errors:
                validation_results[txn.transaction_id] = errors
        return validation_results

    @classmethod
    def get_validation_summary(cls, validation_results: Dict[str, List[str]]) -> Dict[str, Any]:
        total_records = len(validation_results)
        valid_records = sum(1 for errors in validation_results.values() if not errors)
        invalid_records = total_records - valid_records
        total_errors = sum(len(errors) for errors in validation_results.values())

        return {
            "total_records": total_records,
            "valid_records": valid_records,
            "invalid_records": invalid_records,
            "total_errors": total_errors,
            "validation_rate": valid_records / total_records if total_records > 0 else 0.0,
        }
