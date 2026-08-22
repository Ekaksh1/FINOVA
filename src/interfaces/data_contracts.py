from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime
from ..models.schemas import Transaction, Customer, Merchant, Invoice, Payment, Refund, Settlement, Account, PaymentMethodInfo
from ..models.results import ReconciliationSummary, ReconciliationMatch


class IDataEngine(ABC):
    @abstractmethod
    def ingest_transactions(self, records: List[Dict[str, Any]]) -> List[Transaction]:
        pass

    @abstractmethod
    def validate_schema(self, record: Dict[str, Any]) -> bool:
        pass

    @abstractmethod
    def normalize_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        pass

    @abstractmethod
    def detect_duplicates(self, transactions: List[Transaction]) -> List[Transaction]:
        pass

    @abstractmethod
    def resolve_entities(self, records: List[Dict[str, Any]]) -> Dict[str, List]:
        pass

    @abstractmethod
    def get_unified_dataset(self) -> List[Transaction]:
        pass

    @abstractmethod
    def get_customer(self, customer_id: str) -> Optional[Customer]:
        pass

    @abstractmethod
    def get_merchant(self, merchant_id: str) -> Optional[Merchant]:
        pass

    @abstractmethod
    def get_transaction(self, transaction_id: str) -> Optional[Transaction]:
        pass

    @abstractmethod
    def get_transactions_by_customer(self, customer_id: str) -> List[Transaction]:
        pass

    @abstractmethod
    def get_transactions_by_merchant(self, merchant_id: str) -> List[Transaction]:
        pass


class IReconciliationEngine(ABC):
    @abstractmethod
    def match_transaction_payment(self, transactions: List[Transaction], payments: List[Payment]) -> List[ReconciliationMatch]:
        pass

    @abstractmethod
    def match_payment_invoice(self, payments: List[Payment], invoices: List[Invoice]) -> List[ReconciliationMatch]:
        pass

    @abstractmethod
    def match_invoice_settlement(self, invoices: List[Invoice], settlements: List[Settlement]) -> List[ReconciliationMatch]:
        pass

    @abstractmethod
    def run_full_reconciliation(self) -> ReconciliationSummary:
        pass

    @abstractmethod
    def get_unmatched_records(self) -> Dict[str, List]:
        pass

    @abstractmethod
    def get_reconciliation_metrics(self) -> Dict[str, Any]:
        pass


class IAnomalyDetector(ABC):
    @abstractmethod
    def extract_features(self, transactions: List[Transaction], customers: Dict[str, Customer]) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    def detect_anomalies(self, features: List[Dict[str, Any]]) -> List[AnomalyDetectionResult]:
        pass

    @abstractmethod
    def get_anomaly_score(self, transaction_id: str) -> Optional[float]:
        pass

    @abstractmethod
    def get_anomalies_by_customer(self, customer_id: str) -> List[AnomalyDetectionResult]:
        pass

    @abstractmethod
    def get_anomalies_by_merchant(self, merchant_id: str) -> List[AnomalyDetectionResult]:
        pass


class IRiskEngine(ABC):
    @abstractmethod
    def calculate_risk_score(self, transaction: Transaction, anomaly_result: AnomalyDetectionResult, reconciliation_status: Optional[str]) -> RiskAssessment:
        pass

    @abstractmethod
    def calculate_financial_exposure(self, risk_assessments: List[RiskAssessment]) -> Decimal:
        pass

    @abstractmethod
    def get_high_risk_transactions(self, min_score: float = 70.0) -> List[RiskAssessment]:
        pass

    @abstractmethod
    def get_risk_distribution(self) -> Dict[str, int]:
        pass


class IAuditLogger(ABC):
    @abstractmethod
    def log_event(self, entry: AuditEntry) -> str:
        pass

    @abstractmethod
    def get_audit_trail(self, transaction_id: str) -> List[AuditEntry]:
        pass

    @abstractmethod
    def get_audit_trail_by_action(self, action: AuditAction) -> List[AuditEntry]:
        pass

    @abstractmethod
    def get_audit_trail_by_date_range(self, start: datetime, end: datetime) -> List[AuditEntry]:
        pass
