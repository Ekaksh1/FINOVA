import logging
from typing import Any, Dict, List, Optional, Type, TypeVar
from datetime import datetime
from decimal import Decimal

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
)
from src.models.results import (
    AnomalyDetectionResult,
    RiskAssessment,
    ReconciliationMatch,
    ReconciliationSummary,
    AuditEntry,
    ControllerToolCall,
)

T = TypeVar("T")


class PersistenceError(Exception):
    pass


class SupabaseRepository:
    def __init__(self):
        if not Settings.SUPABASE_ENABLED:
            self._client = None
            return
        try:
            from supabase import create_client
            self._client = create_client(Settings.SUPABASE_URL, Settings.SUPABASE_KEY)
        except Exception as exc:
            raise PersistenceError(f"Failed to initialize Supabase client: {exc}") from exc

    @property
    def available(self) -> bool:
        return self._client is not None

    def _table(self, name: str):
        if not self._client:
            raise PersistenceError("Supabase is not configured")
        return self._client.table(name)

    def _to_json(self, model: Any) -> Dict[str, Any]:
        data = model.model_dump(mode="json")
        return self._sanitize_for_postgrest(data)

    def _sanitize_for_postgrest(self, data: Dict[str, Any]) -> Dict[str, Any]:
        sanitized = {}
        for key, value in data.items():
            if value is None:
                sanitized[key] = None
            elif isinstance(value, Decimal):
                sanitized[key] = float(value)
            elif isinstance(value, datetime):
                sanitized[key] = value.isoformat()
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_for_postgrest(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    self._sanitize_for_postgrest(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                sanitized[key] = value
        return sanitized

    def _from_json(self, data: Dict[str, Any], model_class: Type[T]) -> T:
        return model_class(**data)

    def _execute_safe(self, table: str, operation: str, payload: Any, index: str = "id"):
        if not self._client:
            return None
        import re

        def _do_op(data):
            tbl = self._table(table)
            if operation == "insert":
                return tbl.insert(data).execute()
            elif operation == "upsert":
                return tbl.upsert(data, on_conflict=index).execute()
            return None

        try:
            return _do_op(payload)
        except Exception as exc:
            err_msg = str(exc)
            if "Could not find the" in err_msg and "column" in err_msg:
                match = re.search(r"Could not find the ['\"]([^'\"]+)['\"] column", err_msg)
                missing_col = match.group(1) if match else "tenant_id"
                logging.warning("Supabase schema column '%s' not found in table '%s'. Retrying without it.", missing_col, table)
                if isinstance(payload, list):
                    cleaned = [{k: v for k, v in item.items() if k != missing_col} for item in payload]
                elif isinstance(payload, dict):
                    cleaned = {k: v for k, v in payload.items() if k != missing_col}
                else:
                    cleaned = payload
                try:
                    return _do_op(cleaned)
                except Exception as retry_exc:
                    # If there's another missing column, strip tenant_id by default as well
                    if "tenant_id" not in (missing_col, ""):
                        if isinstance(cleaned, list):
                            cleaned2 = [{k: v for k, v in item.items() if k != "tenant_id"} for item in cleaned]
                        elif isinstance(cleaned, dict):
                            cleaned2 = {k: v for k, v in cleaned.items() if k != "tenant_id"}
                        else:
                            cleaned2 = cleaned
                        try:
                            return _do_op(cleaned2)
                        except Exception:
                            pass
                    logging.warning("Supabase persistence operation failed after column strip: %s", retry_exc)
                    return None
            else:
                logging.warning("Supabase persistence operation on '%s' failed: %s", table, exc)
                return None

    def insert(self, table: str, model: Any) -> Dict[str, Any]:
        payload = self._to_json(model)
        if not self._client:
            return payload
        result = self._execute_safe(table, "insert", payload)
        return result.data[0] if result and result.data else payload

    def upsert(self, table: str, model: Any, index: str = "id") -> Dict[str, Any]:
        payload = self._to_json(model)
        if not self._client:
            return payload
        result = self._execute_safe(table, "upsert", payload, index=index)
        return result.data[0] if result and result.data else payload

    def get(self, table: str, id_value: str, id_column: str = "id") -> Optional[Dict[str, Any]]:
        if not self._client:
            return None
        try:
            result = self._table(table).select("*").eq(id_column, id_value).execute()
            return result.data[0] if result.data else None
        except Exception as exc:
            logging.warning("Supabase get failed: %s", exc)
            return None

    def get_all(self, table: str, filters: Optional[Dict[str, Any]] = None, tenant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if not self._client:
            return []
        try:
            query = self._table(table).select("*")
            if tenant_id:
                query = query.eq("tenant_id", tenant_id)
            if filters:
                for key, value in filters.items():
                    query = query.eq(key, value)
            result = query.execute()
            return result.data or []
        except Exception as exc:
            logging.warning("Supabase get_all on '%s' failed: %s", table, exc)
            return []

    def delete(self, table: str, id_value: str, id_column: str = "id") -> bool:
        if not self._client:
            return False
        try:
            result = self._table(table).delete().eq(id_column, id_value).execute()
            return len(result.data) > 0
        except Exception as exc:
            logging.warning("Supabase delete failed: %s", exc)
            return False

    def insert_many(self, table: str, models: List[Any]) -> List[Dict[str, Any]]:
        payload = [self._to_json(m) for m in models]
        if not payload or not self._client:
            return payload
        result = self._execute_safe(table, "insert", payload)
        return result.data if result and result.data else payload

    def upsert_many(self, table: str, models: List[Any], index: str = "id") -> List[Dict[str, Any]]:
        payload = [self._to_json(m) for m in models]
        if not payload or not self._client:
            return payload
        result = self._execute_safe(table, "upsert", payload, index=index)
        return result.data if result and result.data else payload

    def save_transactions(self, transactions: List[Transaction]) -> List[Dict[str, Any]]:
        return self.upsert_many("transactions", transactions, index="transaction_id")

    def save_customers(self, customers: List[Customer]) -> List[Dict[str, Any]]:
        return self.upsert_many("customers", customers, index="customer_id")

    def save_merchants(self, merchants: List[Merchant]) -> List[Dict[str, Any]]:
        return self.upsert_many("merchants", merchants, index="merchant_id")

    def save_invoices(self, invoices: List[Invoice]) -> List[Dict[str, Any]]:
        return self.upsert_many("invoices", invoices, index="invoice_id")

    def save_payments(self, payments: List[Payment]) -> List[Dict[str, Any]]:
        return self.upsert_many("payments", payments, index="payment_id")

    def save_refunds(self, refunds: List[Refund]) -> List[Dict[str, Any]]:
        return self.upsert_many("refunds", refunds, index="refund_id")

    def save_settlements(self, settlements: List[Settlement]) -> List[Dict[str, Any]]:
        return self.upsert_many("settlements", settlements, index="settlement_id")

    def save_accounts(self, accounts: List[Account]) -> List[Dict[str, Any]]:
        return self.upsert_many("accounts", accounts, index="account_id")

    def save_payment_methods(self, methods: List[PaymentMethodInfo]) -> List[Dict[str, Any]]:
        return self.upsert_many("payment_methods", methods, index="method_id")

    def save_anomaly_results(self, results: List[AnomalyDetectionResult]) -> List[Dict[str, Any]]:
        return self.upsert_many("anomaly_results", results, index="transaction_id")

    def save_risk_assessments(self, assessments: List[RiskAssessment]) -> List[Dict[str, Any]]:
        return self.upsert_many("risk_assessments", assessments, index="transaction_id")

    def save_reconciliation_matches(self, matches: List[ReconciliationMatch]) -> List[Dict[str, Any]]:
        return self.upsert_many("reconciliation_matches", matches, index="match_id")

    def save_audit_entries(self, entries: List[AuditEntry]) -> List[Dict[str, Any]]:
        return self.upsert_many("audit_entries", entries, index="audit_id")

    def save_tool_calls(self, calls: List[ControllerToolCall]) -> List[Dict[str, Any]]:
        return self.upsert_many("controller_tool_calls", calls, index="tool_call_id")

    def load_transactions(self) -> List[Transaction]:
        rows = self.get_all("transactions")
        return [self._from_json(r, Transaction) for r in rows]

    def load_customers(self) -> List[Customer]:
        rows = self.get_all("customers")
        return [self._from_json(r, Customer) for r in rows]

    def load_merchants(self) -> List[Merchant]:
        rows = self.get_all("merchants")
        return [self._from_json(r, Merchant) for r in rows]

    def load_invoices(self) -> List[Invoice]:
        rows = self.get_all("invoices")
        return [self._from_json(r, Invoice) for r in rows]

    def load_payments(self) -> List[Payment]:
        rows = self.get_all("payments")
        return [self._from_json(r, Payment) for r in rows]

    def load_refunds(self) -> List[Refund]:
        rows = self.get_all("refunds")
        return [self._from_json(r, Refund) for r in rows]

    def load_settlements(self) -> List[Settlement]:
        rows = self.get_all("settlements")
        return [self._from_json(r, Settlement) for r in rows]

    def load_anomaly_results(self) -> List[AnomalyDetectionResult]:
        rows = self.get_all("anomaly_results")
        return [self._from_json(r, AnomalyDetectionResult) for r in rows]

    def load_risk_assessments(self) -> List[RiskAssessment]:
        rows = self.get_all("risk_assessments")
        return [self._from_json(r, RiskAssessment) for r in rows]

    def load_reconciliation_matches(self) -> List[ReconciliationMatch]:
        rows = self.get_all("reconciliation_matches")
        return [self._from_json(r, ReconciliationMatch) for r in rows]

    def load_audit_entries(self) -> List[AuditEntry]:
        rows = self.get_all("audit_entries")
        return [self._from_json(r, AuditEntry) for r in rows]
