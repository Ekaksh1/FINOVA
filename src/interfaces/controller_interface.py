from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from datetime import datetime
from ..models.schemas import Transaction, Customer, Merchant, Invoice, Payment, Refund, Settlement
from ..models.results import (
    AnomalyDetectionResult,
    RiskAssessment,
    ReconciliationSummary,
    ReconciliationMatch,
    AuditEntry,
    ControllerToolCall,
    AuditAction,
)


class IControllerTool(ABC):
    @abstractmethod
    def get_transaction(self, transaction_id: str) -> Optional[Transaction]:
        pass

    @abstractmethod
    def search_transactions(self, **filters) -> List[Transaction]:
        pass

    @abstractmethod
    def check_invoice(self, invoice_id: str) -> Optional[Invoice]:
        pass

    @abstractmethod
    def check_settlement(self, settlement_id: str) -> Optional[Settlement]:
        pass

    @abstractmethod
    def analyze_customer(self, customer_id: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def calculate_exposure(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def run_reconciliation(self) -> ReconciliationSummary:
        pass

    @abstractmethod
    def run_anomaly_analysis(self) -> List[AnomalyDetectionResult]:
        pass

    @abstractmethod
    def calculate_risk(self, transaction_id: str) -> Optional[RiskAssessment]:
        pass

    @abstractmethod
    def generate_financial_summary(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def create_alert(self, transaction_id: str, risk_level: str) -> str:
        pass

    @abstractmethod
    def request_human_approval(self, transaction_id: str, recommendation: str) -> str:
        pass


class IAIFinanceController(ABC):
    @abstractmethod
    def investigate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        pass

    @abstractmethod
    def explain(self, transaction_id: str) -> str:
        pass

    @abstractmethod
    def prioritize(self, transactions: List[str]) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    def recommend(self, transaction_id: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def act(self, transaction_id: str, action: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def verify(self, transaction_id: str, action_taken: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def get_tool_call_history(self) -> List[ControllerToolCall]:
        pass

    @abstractmethod
    def get_last_recommendation(self) -> Optional[Dict[str, Any]]:
        pass
