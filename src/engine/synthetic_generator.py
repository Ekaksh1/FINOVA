import logging
import random
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict

import numpy as np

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
    TransactionStatus,
    PaymentMethod,
    Currency,
)
from src.models.results import AnomalyType


class SyntheticDataGenerator:
    logger = logging.getLogger(__name__)

    def __init__(self, seed: int = None, n_transactions: int = None):
        self.seed = seed if seed is not None else Settings.RANDOM_SEED
        self.n_transactions = n_transactions if n_transactions is not None else Settings.SYNTHETIC_TRANSACTION_COUNT
        self.anomaly_rate = Settings.ANOMALY_INJECTION_RATE

        self._rng = random.Random(self.seed)
        self._np_rng = np.random.RandomState(self.seed)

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

        self.merchant_categories = [
            "retail", "electronics", "groceries", "travel", "dining",
            "healthcare", "entertainment", "education", "utilities", "automotive"
        ]

        self.indian_cities = [
            "Mumbai", "Delhi", "Bangalore", "Hyderabad", "Chennai",
            "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow"
        ]

        self.payment_methods_list = list(PaymentMethod)

    def _generate_customers(self, n_customers: int = 5000) -> List[Customer]:
        customers = []
        for i in range(n_customers):
            customer_id = f"CUST_{i:06d}"
            name = f"Customer {i}"
            email = f"[SYNTHETIC]customer{i}@example.com"
            phone = f"[SYNTHETIC]+91{self._rng.randint(7000000000, 9999999999)}"
            location = self._rng.choice(self.indian_cities)
            account_creation = datetime.now(timezone.utc) - timedelta(days=self._rng.randint(30, 3650))
            avg_amount = Decimal(str(self._rng.randint(500, 5000)))
            customer = Customer(
                customer_id=customer_id,
                name=name,
                email=email,
                phone=phone,
                location=location,
                account_creation_date=account_creation,
                risk_profile=self._rng.choices(["low", "medium", "high"], weights=[0.85, 0.12, 0.03])[0],
                metadata={"avg_amount": str(avg_amount), "generated_by": "SyntheticDataGenerator"},
            )
            customers.append(customer)
        return customers

    def _generate_merchants(self, n_merchants: int = 500) -> List[Merchant]:
        merchants = []
        for i in range(n_merchants):
            merchant_id = f"MERCH_{i:06d}"
            category = self._rng.choice(self.merchant_categories)
            name = f"{category.title()} Merchant {i}"
            location = self._rng.choice(self.indian_cities)
            mcc_code = f"{self._rng.randint(1000, 9999)}"
            merchant = Merchant(
                merchant_id=merchant_id,
                name=name,
                category=category,
                location=location,
                mcc_code=mcc_code,
            )
            merchants.append(merchant)
        return merchants

    def _generate_accounts_and_payment_methods(self, customers: List[Customer]) -> Tuple[List[Account], List[PaymentMethodInfo]]:
        accounts = []
        payment_methods = []
        for customer in customers:
            account = Account(
                account_id=f"ACC_{customer.customer_id}",
                customer_id=customer.customer_id,
                account_type=self._rng.choice(["savings", "current", "salary"]),
                balance=Decimal(str(self._rng.randint(1000, 500000))),
                created_at=customer.account_creation_date,
                status="active",
            )
            accounts.append(account)

            n_methods = self._rng.randint(1, 3)
            for j in range(n_methods):
                method_type = self._rng.choice(self.payment_methods_list)
                last_four = f"{self._rng.randint(1000, 9999)}"
                pm = PaymentMethodInfo(
                    method_id=f"PM_{customer.customer_id}_{j}",
                    customer_id=customer.customer_id,
                    method_type=method_type,
                    last_four=last_four,
                    created_at=customer.account_creation_date + timedelta(days=self._rng.randint(0, 30)),
                )
                payment_methods.append(pm)
        return accounts, payment_methods

    def _generate_transactions(self, customers: List[Customer], merchants: List[Merchant]) -> List[Transaction]:
        transactions = []
        customer_map = {c.customer_id: c for c in customers}
        merchant_map = {m.merchant_id: m for m in merchants}

        base_time = datetime.now(timezone.utc) - timedelta(days=90)

        for i in range(self.n_transactions):
            customer = self._rng.choice(customers)
            merchant = self._rng.choice(merchants)

            customer_avg = Decimal(customer.metadata.get("avg_amount", "1000"))
            amount = self._generate_amount(customer_avg)

            hour_weights = [1 if 9 <= h <= 21 else 0.2 for h in range(24)]
            hour = self._rng.choices(range(24), weights=hour_weights, k=1)[0]
            minute = self._rng.randint(0, 59)
            second = self._rng.randint(0, 59)
            timestamp = base_time + timedelta(
                days=self._rng.randint(0, 90),
                hours=hour,
                minutes=minute,
                seconds=second,
            )

            status = self._rng.choices(
                list(TransactionStatus),
                weights=[0.05, 0.85, 0.05, 0.03, 0.02],
                k=1,
            )[0]

            payment_method = self._rng.choice(self.payment_methods_list)

            txn = Transaction(
                transaction_id=f"TX_{i:08d}",
                customer_id=customer.customer_id,
                merchant_id=merchant.merchant_id,
                amount=amount,
                currency=Currency.INR,
                timestamp=timestamp,
                payment_method=payment_method,
                status=status,
                fees=Decimal(str(round(float(amount) * self._rng.uniform(0.01, 0.03), 2))),
                location=self._rng.choice(self.indian_cities),
                device_info=self._rng.choice(["mobile", "web", "pos", "tablet"]),
            )
            transactions.append(txn)
        return transactions

    def _generate_amount(self, customer_avg: Decimal) -> Decimal:
        base = float(customer_avg)
        variation = self._rng.uniform(0.5, 2.0)
        amount = max(10.0, base * variation)
        return Decimal(str(round(amount, 2)))

    def _generate_related_entities(self, transactions: List[Transaction]) -> Tuple[List[Invoice], List[Payment], List[Refund], List[Settlement]]:
        invoices = []
        payments = []
        refunds = []
        settlements = []

        merchant_transactions: Dict[str, List[Transaction]] = defaultdict(list)
        for txn in transactions:
            merchant_transactions[txn.merchant_id].append(txn)

        for txn in transactions:
            if txn.metadata.get("anomaly_type") == AnomalyType.MISSING_TRANSACTION.value:
                continue

            invoice = Invoice(
                invoice_id=f"INV_{txn.transaction_id}",
                transaction_id=txn.transaction_id,
                amount=txn.amount,
                currency=txn.currency,
                issue_date=txn.timestamp,
                due_date=txn.timestamp + timedelta(days=30),
                status="issued" if txn.status == TransactionStatus.COMPLETED else "cancelled",
            )
            invoices.append(invoice)

            payment_amount = txn.amount
            if txn.metadata.get("anomaly_type") == AnomalyType.AMOUNT_MISMATCH.value:
                payment_amount = Decimal(txn.metadata.get("original_amount", str(txn.amount)))

            payment_date = txn.timestamp + timedelta(minutes=self._rng.randint(1, 60))
            if txn.metadata.get("anomaly_type") == AnomalyType.UNUSUAL_TIMING.value:
                payment_date = txn.timestamp + timedelta(hours=self._rng.randint(2, 4))

            payment_transaction_id = txn.transaction_id
            if txn.metadata.get("is_duplicate") == "true":
                payment_transaction_id = txn.metadata.get("original_transaction_id", txn.transaction_id)

            payment = Payment(
                payment_id=f"PAY_{txn.transaction_id}",
                transaction_id=payment_transaction_id,
                amount=payment_amount,
                currency=txn.currency,
                payment_date=payment_date,
                payment_method=txn.payment_method,
                status=txn.status,
            )
            payments.append(payment)

            if txn.status == TransactionStatus.REFUNDED and self._rng.random() < 0.3:
                refund = Refund(
                    refund_id=f"REF_{txn.transaction_id}",
                    transaction_id=txn.transaction_id,
                    amount=txn.amount,
                    currency=txn.currency,
                    refund_date=txn.timestamp + timedelta(days=self._rng.randint(1, 15)),
                    reason=self._rng.choice(["customer_request", "fraud", "duplicate", "other"]),
                    status="processed",
                )
                refunds.append(refund)

        for merchant_id, txns in merchant_transactions.items():
            completed_txns = [t for t in txns if t.status == TransactionStatus.COMPLETED]
            total_amount = sum(txn.amount for txn in completed_txns)
            if total_amount > 0:
                settlement_date = datetime.now(timezone.utc) - timedelta(days=self._rng.randint(1, 30))
                settlement_amount = total_amount
                anomalous_txns = [t for t in completed_txns if t.metadata.get("anomaly_type") == AnomalyType.SETTLEMENT_MISMATCH.value]
                if anomalous_txns:
                    offset = Decimal(str(anomalous_txns[0].metadata.get("settlement_offset", "0.3")))
                    settlement_amount = total_amount * (Decimal("1.0") - offset)

                settlement = Settlement(
                    settlement_id=f"SETT_{merchant_id}_{len(settlements):06d}",
                    merchant_id=merchant_id,
                    amount=settlement_amount,
                    currency=Currency.INR,
                    settlement_date=settlement_date,
                    status="completed",
                    transaction_ids=[txn.transaction_id for txn in completed_txns],
                    fees=Decimal(str(round(float(total_amount) * self._rng.uniform(0.01, 0.03), 2))),
                )
                settlements.append(settlement)

        return invoices, payments, refunds, settlements

    def _inject_anomalies(self, transactions: List[Transaction]) -> List[Transaction]:
        n_anomalies = int(self.n_transactions * self.anomaly_rate)
        anomaly_indices = self._rng.sample(range(len(transactions)), min(n_anomalies, len(transactions)))

        anomaly_types = [
            AnomalyType.DUPLICATE_TRANSACTION,
            AnomalyType.MISSING_TRANSACTION,
            AnomalyType.AMOUNT_MISMATCH,
            AnomalyType.ABNORMAL_PAYMENT,
            AnomalyType.SUSPICIOUS_REFUND,
            AnomalyType.BURST_FAILED_PAYMENTS,
            AnomalyType.SETTLEMENT_MISMATCH,
            AnomalyType.UNUSUAL_TIMING,
            AnomalyType.ABNORMAL_BEHAVIOR,
        ]

        duplicate_pairs = []
        burst_customers = []

        for idx in anomaly_indices:
            txn = transactions[idx]
            anomaly_type = self._rng.choice(anomaly_types)

            if anomaly_type == AnomalyType.DUPLICATE_TRANSACTION:
                duplicate_txn = Transaction(
                    transaction_id=f"TX_DUP_{idx:08d}",
                    customer_id=txn.customer_id,
                    merchant_id=txn.merchant_id,
                    amount=txn.amount,
                    currency=txn.currency,
                    timestamp=txn.timestamp + timedelta(seconds=self._rng.randint(1, 5)),
                    payment_method=txn.payment_method,
                    status=txn.status,
                    invoice_id=txn.invoice_id,
                    settlement_id=txn.settlement_id,
                    refund_status=txn.refund_status,
                    fees=txn.fees,
                    location=txn.location,
                    device_info=txn.device_info,
                )
                duplicate_txn.metadata["is_duplicate"] = "true"
                duplicate_txn.metadata["original_transaction_id"] = txn.transaction_id
                transactions.append(duplicate_txn)
                duplicate_pairs.append((txn.transaction_id, duplicate_txn.transaction_id))
                self.anomaly_transaction_ids.add(duplicate_txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": duplicate_txn.transaction_id,
                    "anomaly_type": AnomalyType.DUPLICATE_TRANSACTION,
                    "anomaly_severity": "high",
                    "injection_notes": f"Duplicate of {txn.transaction_id}",
                })

            elif anomaly_type == AnomalyType.MISSING_TRANSACTION:
                txn.metadata["anomaly_type"] = AnomalyType.MISSING_TRANSACTION.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.MISSING_TRANSACTION,
                    "anomaly_severity": "medium",
                    "injection_notes": "Expected payment or invoice is missing",
                })

            elif anomaly_type == AnomalyType.AMOUNT_MISMATCH:
                original_amount = txn.amount
                inflated_amount = txn.amount * Decimal(str(self._rng.randint(3, 10)))
                txn.amount = inflated_amount
                txn.metadata["original_amount"] = str(original_amount)
                txn.metadata["anomaly_type"] = AnomalyType.AMOUNT_MISMATCH.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.AMOUNT_MISMATCH,
                    "anomaly_severity": "high",
                    "injection_notes": f"Amount inflated to {inflated_amount}",
                })

            elif anomaly_type == AnomalyType.ABNORMAL_PAYMENT:
                large_amount = Decimal(str(self._rng.randint(100000, 500000)))
                txn.amount = large_amount
                txn.metadata["anomaly_type"] = AnomalyType.ABNORMAL_PAYMENT.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.ABNORMAL_PAYMENT,
                    "anomaly_severity": "critical",
                    "injection_notes": f"Abnormally large payment: {large_amount}",
                })

            elif anomaly_type == AnomalyType.SUSPICIOUS_REFUND:
                txn.refund_status = "refunded"
                txn.metadata["anomaly_type"] = AnomalyType.SUSPICIOUS_REFUND.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.SUSPICIOUS_REFUND,
                    "anomaly_severity": "medium",
                    "injection_notes": "Suspicious refund pattern",
                })

            elif anomaly_type == AnomalyType.BURST_FAILED_PAYMENTS:
                burst_customers.append(txn.customer_id)
                txn.status = TransactionStatus.FAILED
                txn.metadata["anomaly_type"] = AnomalyType.BURST_FAILED_PAYMENTS.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.BURST_FAILED_PAYMENTS,
                    "anomaly_severity": "medium",
                    "injection_notes": "Burst of failed payments",
                })

            elif anomaly_type == AnomalyType.SETTLEMENT_MISMATCH:
                txn.metadata["anomaly_type"] = AnomalyType.SETTLEMENT_MISMATCH.value
                txn.metadata["settlement_offset"] = str(self._rng.uniform(0.2, 0.5))
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.SETTLEMENT_MISMATCH,
                    "anomaly_severity": "medium",
                    "injection_notes": "Settlement amount mismatch",
                })

            elif anomaly_type == AnomalyType.UNUSUAL_TIMING:
                txn.timestamp = datetime.now(timezone.utc).replace(hour=self._rng.randint(2, 5), minute=self._rng.randint(0, 59))
                txn.metadata["anomaly_type"] = AnomalyType.UNUSUAL_TIMING.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.UNUSUAL_TIMING,
                    "anomaly_severity": "low",
                    "injection_notes": "Transaction at unusual hour",
                })

            elif anomaly_type == AnomalyType.ABNORMAL_BEHAVIOR:
                txn.device_info = "unknown_device"
                txn.metadata["anomaly_type"] = AnomalyType.ABNORMAL_BEHAVIOR.value
                self.anomaly_transaction_ids.add(txn.transaction_id)
                self.ground_truth.append({
                    "transaction_id": txn.transaction_id,
                    "anomaly_type": AnomalyType.ABNORMAL_BEHAVIOR,
                    "anomaly_severity": "medium",
                    "injection_notes": "Abnormal customer behavior pattern",
                })

        for customer_id in burst_customers:
            burst_txns = [t for t in transactions if t.customer_id == customer_id and t.status == TransactionStatus.FAILED]
            if len(burst_txns) >= 3:
                for txn in burst_txns:
                    if txn.transaction_id not in self.anomaly_transaction_ids:
                        self.anomaly_transaction_ids.add(txn.transaction_id)
                        self.ground_truth.append({
                            "transaction_id": txn.transaction_id,
                            "anomaly_type": AnomalyType.BURST_FAILED_PAYMENTS,
                            "anomaly_severity": "medium",
                            "injection_notes": "Part of burst failed payment pattern",
                        })

        return transactions

    def generate(self) -> Tuple[List[Customer], List[Merchant], List[Transaction], List[Invoice], List[Payment], List[Refund], List[Settlement], List[Account], List[PaymentMethodInfo]]:
        self.logger.info("Generating synthetic data with seed=%s, n_transactions=%s", self.seed, self.n_transactions)

        n_customers = min(5000, max(100, self.n_transactions * 5))
        n_merchants = min(500, max(20, self.n_transactions // 5))
        self.customers = self._generate_customers(n_customers=n_customers)
        self.logger.info("  Generated %s customers", len(self.customers))

        self.merchants = self._generate_merchants(n_merchants=n_merchants)
        self.logger.info("  Generated %s merchants", len(self.merchants))

        self.accounts, self.payment_methods = self._generate_accounts_and_payment_methods(self.customers)
        self.logger.info("  Generated %s accounts and %s payment methods", len(self.accounts), len(self.payment_methods))

        self.transactions = self._generate_transactions(self.customers, self.merchants)
        self.logger.info("  Generated %s transactions", len(self.transactions))

        self.transactions = self._inject_anomalies(self.transactions)
        self.logger.info("  Injected anomalies. Total transactions: %s", len(self.transactions))
        self.logger.info("  Anomaly transaction IDs: %s", len(self.anomaly_transaction_ids))

        self.invoices, self.payments, self.refunds, self.settlements = self._generate_related_entities(self.transactions)
        self.logger.info("  Generated %s invoices, %s payments, %s refunds, %s settlements", len(self.invoices), len(self.payments), len(self.refunds), len(self.settlements))

        return (
            self.customers,
            self.merchants,
            self.transactions,
            self.invoices,
            self.payments,
            self.refunds,
            self.settlements,
            self.accounts,
            self.payment_methods,
        )

    def get_ground_truth(self) -> List[Dict[str, Any]]:
        return self.ground_truth

    def get_anomaly_transaction_ids(self) -> set:
        return self.anomaly_transaction_ids

    def get_statistics(self) -> Dict[str, Any]:
        return {
            "total_customers": len(self.customers),
            "total_merchants": len(self.merchants),
            "total_transactions": len(self.transactions),
            "total_invoices": len(self.invoices),
            "total_payments": len(self.payments),
            "total_refunds": len(self.refunds),
            "total_settlements": len(self.settlements),
            "total_accounts": len(self.accounts),
            "total_payment_methods": len(self.payment_methods),
            "anomaly_count": len(self.anomaly_transaction_ids),
            "anomaly_rate": len(self.anomaly_transaction_ids) / len(self.transactions) if self.transactions else 0,
            "ground_truth_count": len(self.ground_truth),
        }
