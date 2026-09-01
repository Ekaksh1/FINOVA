import logging
from typing import List, Optional, Dict, Any
from collections import defaultdict

from config.settings import Settings
from src.models.schemas import (
    Customer,
    Merchant,
    Transaction,
    Invoice,
    Payment,
    Refund,
    Settlement,
    Account,
    PaymentMethodInfo,
)
from src.models.results import ReconciliationSummary, ReconciliationMatch
from src.interfaces.data_contracts import IDataEngine, IReconciliationEngine, IAnomalyDetector, IRiskEngine, IAuditLogger
from src.engine.synthetic_generator import SyntheticDataGenerator
from src.engine.validator import DataValidator
from src.engine.normalizer import DataNormalizer
from src.persistence.supabase_repository import SupabaseRepository


class FinancialDataEngine(IDataEngine):
    logger = logging.getLogger(__name__)

    def __init__(self, seed: int = None, n_transactions: int = None, repository: Optional[SupabaseRepository] = None):
        self.seed = seed if seed is not None else Settings.RANDOM_SEED
        self.n_transactions = n_transactions if n_transactions is not None else Settings.SYNTHETIC_TRANSACTION_COUNT
        self.repository = repository

        self.generator = SyntheticDataGenerator(seed=self.seed, n_transactions=self.n_transactions)

        self.customers: List[Customer] = []
        self.merchants: List[Merchant] = []
        self.transactions: List[Transaction] = []
        self.invoices: List[Invoice] = []
        self.payments: List[Payment] = []
        self.refunds: List[Refund] = []
        self.settlements: List[Settlement] = []
        self.accounts: List[Account] = []
        self.payment_methods: List[PaymentMethodInfo] = []

        self.ground_truth: List[Dict[str, Any]] = []
        self.anomaly_transaction_ids: set = set()

        self._customer_index: Dict[str, Customer] = {}
        self._merchant_index: Dict[str, Merchant] = {}
        self._transaction_index: Dict[str, Transaction] = {}
        self._customer_transaction_index: Dict[str, List[Transaction]] = defaultdict(list)
        self._merchant_transaction_index: Dict[str, List[Transaction]] = defaultdict(list)

        self._validation_results: Dict[str, List[str]] = {}

    def initialize(self) -> None:
        self.logger.info("Initializing Financial Data Engine...")
        (self.customers, self.merchants, self.transactions, self.invoices, self.payments, self.refunds, self.settlements, self.accounts, self.payment_methods) = self.generator.generate()

        self.ground_truth = self.generator.get_ground_truth()
        self.anomaly_transaction_ids = self.generator.get_anomaly_transaction_ids()

        self.logger.info("Normalizing data...")
        self.customers = DataNormalizer.normalize_customers(self.customers)
        self.merchants = DataNormalizer.normalize_merchants(self.merchants)
        self.transactions = DataNormalizer.normalize_transactions(self.transactions)
        self.invoices = DataNormalizer.normalize_invoices(self.invoices)
        self.payments = DataNormalizer.normalize_payments(self.payments)
        self.refunds = DataNormalizer.normalize_refunds(self.refunds)
        self.settlements = DataNormalizer.normalize_settlements(self.settlements)
        self.accounts = DataNormalizer.normalize_accounts(self.accounts)
        self.payment_methods = DataNormalizer.normalize_payment_methods(self.payment_methods)

        self.logger.info("Validating data...")
        self._validation_results = DataValidator.validate_transactions(self.transactions)

        self.logger.info("Building indices...")
        self._build_indices()

        if self.repository and self.repository.available:
            self._persist()

        stats = self.generator.get_statistics()
        self.logger.info("Data Engine initialized: %s transactions, %s anomalies", stats['total_transactions'], stats['anomaly_count'])

    def _persist(self) -> None:
        if not self.repository or not self.repository.available:
            return
        self.repository.save_customers(self.customers)
        self.repository.save_merchants(self.merchants)
        self.repository.save_transactions(self.transactions)
        self.repository.save_invoices(self.invoices)
        self.repository.save_payments(self.payments)
        self.repository.save_refunds(self.refunds)
        self.repository.save_settlements(self.settlements)
        self.repository.save_accounts(self.accounts)
        self.repository.save_payment_methods(self.payment_methods)

    def _build_indices(self) -> None:
        self._customer_index = {c.customer_id: c for c in self.customers}
        self._merchant_index = {m.merchant_id: m for m in self.merchants}
        self._transaction_index = {t.transaction_id: t for t in self.transactions}

        self._customer_transaction_index = defaultdict(list)
        self._merchant_transaction_index = defaultdict(list)
        for txn in self.transactions:
            self._customer_transaction_index[txn.customer_id].append(txn)
            self._merchant_transaction_index[txn.merchant_id].append(txn)

    def ingest_transactions(self, records: List[Dict[str, Any]]) -> List[Transaction]:
        transactions = []
        for record in records:
            errors = DataValidator.validate_transaction(record)
            if errors:
                continue
            normalized = DataNormalizer.normalize_record(record)
            txn = Transaction(**normalized)
            transactions.append(txn)
        self.transactions.extend(transactions)
        self._build_indices()
        if self.repository and self.repository.available:
            self.repository.save_transactions(transactions)
        return transactions

    def load_from_repository(self) -> None:
        if not self.repository or not self.repository.available:
            return
        self.customers = self.repository.load_customers()
        self.merchants = self.repository.load_merchants()
        self.transactions = self.repository.load_transactions()
        self.invoices = self.repository.load_invoices()
        self.payments = self.repository.load_payments()
        self.refunds = self.repository.load_refunds()
        self.settlements = self.repository.load_settlements()
        self._build_indices()

    def validate_schema(self, record: Dict[str, Any]) -> bool:
        record_type = record.get("_type", "transaction")
        errors = DataValidator.validate_schema(record, record_type)
        return len(errors) == 0

    def normalize_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        return DataNormalizer.normalize_record(record)

    def detect_duplicates(self, transactions: List[Transaction]) -> List[Transaction]:
        seen = {}
        duplicates = []
        for txn in transactions:
            key = (txn.customer_id, txn.merchant_id, txn.amount, txn.timestamp.isoformat())
            if key in seen:
                duplicates.append(txn)
            else:
                seen[key] = txn
        return duplicates

    def resolve_entities(self, records: List[Dict[str, Any]]) -> Dict[str, List]:
        customers = []
        merchants = []
        for record in records:
            if record.get("_type") == "customer":
                customers.append(record)
            elif record.get("_type") == "merchant":
                merchants.append(record)
        return {"customers": customers, "merchants": merchants}

    def get_unified_dataset(self) -> List[Transaction]:
        return self.transactions

    def get_customer(self, customer_id: str) -> Optional[Customer]:
        return self._customer_index.get(customer_id)

    def get_merchant(self, merchant_id: str) -> Optional[Merchant]:
        return self._merchant_index.get(merchant_id)

    def get_transaction(self, transaction_id: str) -> Optional[Transaction]:
        return self._transaction_index.get(transaction_id)

    def get_transactions_by_customer(self, customer_id: str) -> List[Transaction]:
        return self._customer_transaction_index.get(customer_id, [])

    def get_transactions_by_merchant(self, merchant_id: str) -> List[Transaction]:
        return self._merchant_transaction_index.get(merchant_id, [])

    def get_invoices(self) -> List[Invoice]:
        return self.invoices

    def get_payments(self) -> List[Payment]:
        return self.payments

    def get_refunds(self) -> List[Refund]:
        return self.refunds

    def get_settlements(self) -> List[Settlement]:
        return self.settlements

    def get_accounts(self) -> List[Account]:
        return self.accounts

    def get_payment_methods(self) -> List[PaymentMethodInfo]:
        return self.payment_methods

    def get_ground_truth(self) -> List[Dict[str, Any]]:
        return self.ground_truth

    def get_anomaly_transaction_ids(self) -> set:
        return self.anomaly_transaction_ids

    def get_validation_summary(self) -> Dict[str, Any]:
        return DataValidator.get_validation_summary(self._validation_results)

    def get_statistics(self) -> Dict[str, Any]:
        return self.generator.get_statistics()
