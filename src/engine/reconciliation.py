from typing import List, Dict, Any, Optional, Set
from decimal import Decimal
from datetime import timedelta

from config.settings import Settings
from src.models.schemas import Transaction, Payment, Invoice, Settlement
from src.models.results import ReconciliationMatch, ReconciliationSummary, ReconciliationStatus
from src.interfaces.data_contracts import IReconciliationEngine
from src.persistence.supabase_repository import SupabaseRepository


class ReconciliationEngine(IReconciliationEngine):
    def __init__(self, data_engine=None, repository: Optional[SupabaseRepository] = None):
        self.data_engine = data_engine
        self._matches: List[ReconciliationMatch] = []
        self._unmatched: Dict[str, List] = {
            "transactions": [],
            "payments": [],
            "invoices": [],
            "settlements": [],
        }
        self.repository = repository

    def _get_amount_tolerance(self) -> Decimal:
        return Decimal(str(Settings.RECONCILIATION_AMOUNT_TOLERANCE))

    def _get_timing_tolerance(self) -> timedelta:
        return timedelta(seconds=Settings.RECONCILIATION_TOLERANCE_SECONDS)

    def match_transaction_payment(
        self, transactions: List[Transaction], payments: List[Payment]
    ) -> List[ReconciliationMatch]:
        matches: List[ReconciliationMatch] = []
        payment_map: Dict[str, List[Payment]] = {}
        for payment in payments:
            payment_map.setdefault(payment.transaction_id, []).append(payment)

        matched_payment_ids: Set[str] = set()

        for txn in transactions:
            tx_payments = payment_map.get(txn.transaction_id, [])
            if not tx_payments:
                if txn.metadata.get("is_duplicate") == "true":
                    original_id = txn.metadata.get("original_transaction_id")
                    if original_id and original_id in payment_map:
                        original_payments = payment_map[original_id]
                        payment = original_payments[0]
                        amount_diff = abs(txn.amount - payment.amount)
                        timing_diff = abs(txn.timestamp - payment.payment_date)
                        match = ReconciliationMatch(
                            match_id=f"TXP_DUP_{txn.transaction_id}_{payment.payment_id}",
                            transaction_id=txn.transaction_id,
                            payment_id=payment.payment_id,
                            status=ReconciliationStatus.DUPLICATE,
                            amount_difference=amount_diff,
                            timing_difference_seconds=int(timing_diff.total_seconds()),
                            notes=f"Duplicate of {original_id}",
                            metadata={"original_transaction_id": original_id},
                        )
                        matches.append(match)
                        continue
                self._unmatched["transactions"].append(txn)
                continue

            for payment in tx_payments:
                matched_payment_ids.add(payment.payment_id)
                amount_diff = abs(txn.amount - payment.amount)
                timing_diff = abs(txn.timestamp - payment.payment_date)

                status = ReconciliationStatus.MATCHED
                notes = []

                if amount_diff > self._get_amount_tolerance():
                    status = ReconciliationStatus.AMOUNT_MISMATCH
                    notes.append(f"Amount difference: {amount_diff}")

                if timing_diff > self._get_timing_tolerance():
                    if status == ReconciliationStatus.MATCHED:
                        status = ReconciliationStatus.TIMING_MISMATCH
                    notes.append(f"Timing difference: {timing_diff}")

                match = ReconciliationMatch(
                    match_id=f"TXP_{txn.transaction_id}_{payment.payment_id}",
                    transaction_id=txn.transaction_id,
                    payment_id=payment.payment_id,
                    status=status,
                    amount_difference=amount_diff,
                    timing_difference_seconds=int(timing_diff.total_seconds()),
                    notes="; ".join(notes) if notes else "Exact match",
                )
                matches.append(match)

        for payment in payments:
            if payment.payment_id not in matched_payment_ids:
                self._unmatched["payments"].append(payment)

        self._matches.extend(matches)
        return matches

    def match_payment_invoice(
        self, payments: List[Payment], invoices: List[Invoice]
    ) -> List[ReconciliationMatch]:
        matches: List[ReconciliationMatch] = []
        invoice_map: Dict[str, List[Invoice]] = {}
        for invoice in invoices:
            invoice_map.setdefault(invoice.transaction_id, []).append(invoice)

        matched_invoice_ids: Set[str] = set()

        for payment in payments:
            tx_invoices = invoice_map.get(payment.transaction_id, [])
            if not tx_invoices:
                self._unmatched["payments"].append(payment)
                continue

            for invoice in tx_invoices:
                matched_invoice_ids.add(invoice.invoice_id)
                amount_diff = abs(payment.amount - invoice.amount)
                timing_diff = abs(payment.payment_date - invoice.issue_date)

                status = ReconciliationStatus.MATCHED
                notes = []

                if amount_diff > self._get_amount_tolerance():
                    status = ReconciliationStatus.AMOUNT_MISMATCH
                    notes.append(f"Amount difference: {amount_diff}")

                if timing_diff > self._get_timing_tolerance():
                    if status == ReconciliationStatus.MATCHED:
                        status = ReconciliationStatus.TIMING_MISMATCH
                    notes.append(f"Timing difference: {timing_diff}")

                match = ReconciliationMatch(
                    match_id=f"PXI_{payment.payment_id}_{invoice.invoice_id}",
                    transaction_id=payment.transaction_id,
                    payment_id=payment.payment_id,
                    invoice_id=invoice.invoice_id,
                    status=status,
                    amount_difference=amount_diff,
                    timing_difference_seconds=int(timing_diff.total_seconds()),
                    notes="; ".join(notes) if notes else "Exact match",
                )
                matches.append(match)

        for invoice in invoices:
            if invoice.invoice_id not in matched_invoice_ids:
                self._unmatched["invoices"].append(invoice)

        self._matches.extend(matches)
        return matches

    def match_invoice_settlement(
        self, invoices: List[Invoice], settlements: List[Settlement]
    ) -> List[ReconciliationMatch]:
        matches: List[ReconciliationMatch] = []
        invoice_map: Dict[str, List[Invoice]] = {}
        for invoice in invoices:
            invoice_map.setdefault(invoice.transaction_id, []).append(invoice)

        matched_settlement_ids: Set[str] = set()
        matched_invoice_ids: Set[str] = set()

        for settlement in settlements:
            tx_ids = set(settlement.transaction_ids)
            if not tx_ids:
                self._unmatched["settlements"].append(settlement)
                matched_settlement_ids.add(settlement.settlement_id)
                continue

            settlement_invoices: List[Invoice] = []
            for tx_id in tx_ids:
                settlement_invoices.extend(invoice_map.get(tx_id, []))

            if not settlement_invoices:
                self._unmatched["settlements"].append(settlement)
                matched_settlement_ids.add(settlement.settlement_id)
                continue

            matched_settlement_ids.add(settlement.settlement_id)
            for inv in settlement_invoices:
                matched_invoice_ids.add(inv.invoice_id)

            total_invoice_amount = sum(inv.amount for inv in settlement_invoices)
            amount_diff = abs(total_invoice_amount - settlement.amount)

            status = ReconciliationStatus.MATCHED
            notes = []

            if amount_diff > self._get_amount_tolerance():
                status = ReconciliationStatus.AMOUNT_MISMATCH
                notes.append(
                    f"Settlement amount {settlement.amount} vs invoice total {total_invoice_amount}, diff: {amount_diff}"
                )

            missing_tx_ids = tx_ids - {inv.transaction_id for inv in settlement_invoices}
            if missing_tx_ids:
                status = ReconciliationStatus.MISSING
                notes.append(f"Missing invoices for {len(missing_tx_ids)} transactions")

            for inv in settlement_invoices:
                match = ReconciliationMatch(
                    match_id=f"IXS_{settlement.settlement_id}_{inv.invoice_id}",
                    transaction_id=inv.transaction_id,
                    invoice_id=inv.invoice_id,
                    settlement_id=settlement.settlement_id,
                    status=status,
                    amount_difference=amount_diff / len(settlement_invoices) if settlement_invoices else Decimal("0"),
                    notes="; ".join(notes) if notes else "Exact match",
                    metadata={
                        "matched_invoice_count": len(settlement_invoices),
                        "settlement_transaction_count": len(tx_ids),
                    },
                )
                matches.append(match)

        for invoice in invoices:
            if invoice.invoice_id not in matched_invoice_ids:
                self._unmatched["invoices"].append(invoice)

        for settlement in settlements:
            if settlement.settlement_id not in matched_settlement_ids:
                self._unmatched["settlements"].append(settlement)

        self._matches.extend(matches)
        return matches

    def run_full_reconciliation(self) -> ReconciliationSummary:
        self._matches = []
        self._unmatched = {
            "transactions": [],
            "payments": [],
            "invoices": [],
            "settlements": [],
        }

        transactions = (
            self.data_engine.get_unified_dataset()
            if self.data_engine
            else []
        )
        payments = (
            self.data_engine.get_payments()
            if self.data_engine
            else []
        )
        invoices = (
            self.data_engine.get_invoices()
            if self.data_engine
            else []
        )
        settlements = (
            self.data_engine.get_settlements()
            if self.data_engine
            else []
        )

        self.match_transaction_payment(transactions, payments)
        self.match_payment_invoice(payments, invoices)
        self.match_invoice_settlement(invoices, settlements)

        matched_count = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.MATCHED
        )
        unmatched_count = sum(len(v) for v in self._unmatched.values())
        amount_mismatch_count = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.AMOUNT_MISMATCH
        )
        missing_count = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.MISSING
        )
        duplicate_count = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.DUPLICATE
        )
        timing_mismatch_count = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.TIMING_MISMATCH
        )
        unresolved_count = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.UNRESOLVED
        )

        total_amount = sum(t.amount for t in transactions)
        reconciled_amount = sum(
            t.amount for t in transactions
            if any(
                m.transaction_id == t.transaction_id and m.status == ReconciliationStatus.MATCHED
                for m in self._matches
            )
        )
        unreconciled_amount = total_amount - reconciled_amount

        reconciliation_rate = (
            (reconciled_amount / total_amount * Decimal(str(100.0))) if total_amount > 0 else Decimal(str(100.0))
        )

        summary = ReconciliationSummary(
            total_transactions=len(transactions),
            matched_count=matched_count,
            unmatched_count=unmatched_count,
            amount_mismatch_count=amount_mismatch_count,
            missing_count=missing_count,
            duplicate_count=duplicate_count,
            timing_mismatch_count=timing_mismatch_count,
            unresolved_count=unresolved_count,
            total_amount=total_amount,
            reconciled_amount=reconciled_amount,
            unreconciled_amount=unreconciled_amount,
            reconciliation_rate=float(reconciliation_rate),
        )

        if self.repository and self.repository.available:
            self.repository.save_reconciliation_matches(self._matches)

        return summary

    def load_reconciliation_matches(self) -> List[ReconciliationMatch]:
        if not self.repository or not self.repository.available:
            return []
        self._matches = self.repository.load_reconciliation_matches()
        return self._matches

    def get_unmatched_records(self) -> Dict[str, List]:
        return self._unmatched

    def get_reconciliation_metrics(self) -> Dict[str, Any]:
        if not self._matches:
            return {
                "total_matches": 0,
                "match_rate": 0.0,
                "amount_mismatch_rate": 0.0,
                "missing_rate": 0.0,
                "timing_mismatch_rate": 0.0,
            }

        total = len(self._matches)
        matched = sum(1 for m in self._matches if m.status == ReconciliationStatus.MATCHED)
        amount_mismatch = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.AMOUNT_MISMATCH
        )
        missing = sum(1 for m in self._matches if m.status == ReconciliationStatus.MISSING)
        timing_mismatch = sum(
            1 for m in self._matches if m.status == ReconciliationStatus.TIMING_MISMATCH
        )

        return {
            "total_matches": total,
            "match_rate": matched / total * 100.0 if total else 0.0,
            "amount_mismatch_rate": amount_mismatch / total * 100.0 if total else 0.0,
            "missing_rate": missing / total * 100.0 if total else 0.0,
            "timing_mismatch_rate": timing_mismatch / total * 100.0 if total else 0.0,
        }

    def get_matches(self) -> List[ReconciliationMatch]:
        return list(self._matches)
