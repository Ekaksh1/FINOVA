import numpy as np
from typing import List, Dict, Any, Tuple
from collections import defaultdict
from bisect import bisect_left

from src.models.schemas import Transaction, Customer, PaymentMethod, TransactionStatus


class FeatureExtractor:
    def extract(
        self,
        transactions: List[Transaction],
        customers: Dict[str, Customer],
    ) -> Tuple[np.ndarray, List[Dict[str, Any]], List[str]]:
        if not transactions:
            return np.array([]), [], []

        customer_txn_counts = defaultdict(int)
        customer_amounts = defaultdict(list)
        customer_last_txn_time = {}
        customer_failed_counts = defaultdict(int)
        merchant_amounts = defaultdict(list)
        txn_key_map = defaultdict(list)

        for txn in transactions:
            customer_txn_counts[txn.customer_id] += 1
            customer_amounts[txn.customer_id].append(float(txn.amount))
            last = customer_last_txn_time.get(txn.customer_id)
            if last is None or txn.timestamp > last:
                customer_last_txn_time[txn.customer_id] = txn.timestamp
            if txn.status == TransactionStatus.FAILED:
                customer_failed_counts[txn.customer_id] += 1
            merchant_amounts[txn.merchant_id].append(float(txn.amount))
            key = (txn.customer_id, txn.merchant_id, float(txn.amount))
            txn_key_map[key].append(txn)

        customer_avg_amount = {}
        customer_std_amount = {}
        for cid, amounts in customer_amounts.items():
            customer_avg_amount[cid] = float(np.mean(amounts))
            customer_std_amount[cid] = float(np.std(amounts)) if len(amounts) > 1 else 1.0

        merchant_avg_amount = {
            mid: float(np.mean(amounts)) for mid, amounts in merchant_amounts.items()
        }
        merchant_std_amount = {
            mid: float(np.std(amounts)) if len(amounts) > 1 else 1.0
            for mid, amounts in merchant_amounts.items()
        }

        sorted_txns = sorted(transactions, key=lambda t: t.timestamp)

        customer_txn_timestamps: Dict[str, List[float]] = defaultdict(list)
        txn_customer_indices: Dict[str, int] = {}
        for txn in sorted_txns:
            cid = txn.customer_id
            txn_customer_indices[txn.transaction_id] = len(customer_txn_timestamps[cid])
            customer_txn_timestamps[cid].append(txn.timestamp.timestamp())

        transaction_velocity: Dict[str, Dict[str, int]] = {}
        for txn in sorted_txns:
            cid = txn.customer_id
            ts_list = customer_txn_timestamps[cid]
            i = txn_customer_indices[txn.transaction_id]
            ts = ts_list[i]
            transaction_velocity[txn.transaction_id] = {
                "5min": i - bisect_left(ts_list, ts - 300, 0, i),
                "1hr": i - bisect_left(ts_list, ts - 3600, 0, i),
                "24hr": i - bisect_left(ts_list, ts - 86400, 0, i),
            }

        payment_methods = list(PaymentMethod)
        statuses = list(TransactionStatus)

        feature_dicts: List[Dict[str, Any]] = []
        transaction_ids: List[str] = []
        feature_matrix: List[List[float]] = []

        for txn in transactions:
            amount = float(txn.amount)
            hour = txn.timestamp.hour + txn.timestamp.minute / 60.0
            day_of_week = txn.timestamp.weekday()

            cust_avg = customer_avg_amount.get(txn.customer_id, amount)
            cust_std = customer_std_amount.get(txn.customer_id, 1.0)
            merch_avg = merchant_avg_amount.get(txn.merchant_id, amount)
            merch_std = merchant_std_amount.get(txn.merchant_id, 1.0)

            last_txn_time = customer_last_txn_time.get(txn.customer_id, txn.timestamp)
            time_diff = (txn.timestamp - last_txn_time).total_seconds()
            if txn.timestamp == last_txn_time:
                time_diff = 0.0

            key = (txn.customer_id, txn.merchant_id, amount)
            nearby = [
                t
                for t in txn_key_map[key]
                if abs((t.timestamp - txn.timestamp).total_seconds()) < 5
                and t.transaction_id != txn.transaction_id
            ]

            vel = transaction_velocity.get(txn.transaction_id, {"5min": 0, "1hr": 0, "24hr": 0})

            feature_dict = {
                "amount_log": float(np.log1p(max(amount, 0.01))),
                "hour_sin": float(np.sin(2 * np.pi * hour / 24)),
                "hour_cos": float(np.cos(2 * np.pi * hour / 24)),
                "day_sin": float(np.sin(2 * np.pi * day_of_week / 7)),
                "day_cos": float(np.cos(2 * np.pi * day_of_week / 7)),
                "is_weekend": 1.0 if day_of_week >= 5 else 0.0,
                "customer_amount_zscore": (amount - cust_avg) / max(cust_std, 1.0),
                "customer_txn_count": float(customer_txn_counts[txn.customer_id]),
                "merchant_amount_zscore": (amount - merch_avg) / max(merch_std, 1.0),
                "time_since_last_txn": max(time_diff, 0.0),
                "payment_method_encoded": float(payment_methods.index(txn.payment_method)),
                "status_encoded": float(statuses.index(txn.status)),
                "is_unknown_device": 1.0 if (txn.device_info or "") == "unknown_device" else 0.0,
                "fees_ratio": float(txn.fees) / max(amount, 0.01),
                "is_refunded": 1.0 if txn.refund_status == "refunded" else 0.0,
                "has_nearby_duplicate": 1.0 if nearby else 0.0,
                "is_failed": 1.0 if txn.status == TransactionStatus.FAILED else 0.0,
                "is_late_night": 1.0 if hour < 5 else 0.0,
                "amount_ratio_customer": amount / max(cust_avg, 0.01),
                "amount_ratio_merchant": amount / max(merch_avg, 0.01),
                "customer_failed_count": float(customer_failed_counts.get(txn.customer_id, 0)),
                "velocity_5min": float(vel["5min"]),
                "velocity_1hr": float(vel["1hr"]),
                "velocity_24hr": float(vel["24hr"]),
            }

            feature_vector = [
                feature_dict["amount_log"],
                feature_dict["hour_sin"],
                feature_dict["hour_cos"],
                feature_dict["day_sin"],
                feature_dict["day_cos"],
                feature_dict["is_weekend"],
                feature_dict["customer_amount_zscore"],
                feature_dict["customer_txn_count"],
                feature_dict["merchant_amount_zscore"],
                feature_dict["time_since_last_txn"],
                feature_dict["payment_method_encoded"],
                feature_dict["status_encoded"],
                feature_dict["is_unknown_device"],
                feature_dict["fees_ratio"],
                feature_dict["is_refunded"],
                feature_dict["has_nearby_duplicate"],
                feature_dict["is_failed"],
                feature_dict["is_late_night"],
                feature_dict["amount_ratio_customer"],
                feature_dict["amount_ratio_merchant"],
                feature_dict["customer_failed_count"],
                feature_dict["velocity_5min"],
                feature_dict["velocity_1hr"],
                feature_dict["velocity_24hr"],
            ]

            feature_dicts.append(feature_dict)
            transaction_ids.append(txn.transaction_id)
            feature_matrix.append(feature_vector)

        return np.array(feature_matrix, dtype=np.float64), feature_dicts, transaction_ids
