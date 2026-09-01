import logging
import numpy as np
from typing import List, Dict, Any, Optional

from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.decomposition import PCA

from config.settings import Settings
from src.models.schemas import Transaction, Customer, TransactionStatus
from src.models.results import AnomalyDetectionResult, AnomalyType
from src.interfaces.data_contracts import IAnomalyDetector
from src.engine.feature_extractor import FeatureExtractor
from src.persistence.supabase_repository import SupabaseRepository

logger = logging.getLogger(__name__)


class AnomalyDetector(IAnomalyDetector):
    def __init__(
        self,
        contamination: float = None,
        score_threshold: float = None,
        repository: Optional[SupabaseRepository] = None,
    ):
        self.contamination = (
            contamination
            if contamination is not None
            else Settings.ANOMALY_ISOLATION_FOREST_CONTAMINATION
        )
        self.score_threshold = (
            score_threshold
            if score_threshold is not None
            else Settings.ANOMALY_SCORE_THRESHOLD
        )

        self.feature_extractor = FeatureExtractor()
        self.isolation_forest = None
        self.pca = None
        self.scaler = None
        self.fitted = False

        self._transactions: List[Transaction] = []
        self._customers: Dict[str, Customer] = {}
        self._feature_dicts: List[Dict[str, Any]] = []
        self._transaction_ids: List[str] = []
        self._anomaly_results: Dict[str, AnomalyDetectionResult] = {}
        self.repository = repository

    def _fit(self, features: List[Dict[str, Any]]) -> None:
        if self.fitted:
            return

        if len(features) < 5:
            logger.warning("Insufficient features (%d) for IsolationForest fit; falling back to rule-based scoring", len(features))
            return

        X = np.array([list(f.values()) for f in features], dtype=np.float64)

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        n_samples, n_features = X_scaled.shape
        n_components = min(n_features, max(1, n_samples - 1))

        self.pca = PCA(n_components=n_components)
        self.pca.fit(X_scaled)

        self.isolation_forest = IsolationForest(
            contamination=self.contamination,
            random_state=Settings.RANDOM_SEED,
        )
        self.isolation_forest.fit(X_scaled)
        self.fitted = True

    def _score(self, features: List[Dict[str, Any]]) -> np.ndarray:
        X = np.array([list(f.values()) for f in features], dtype=np.float64)
        X_scaled = self.scaler.transform(X)

        iso_decisions = self.isolation_forest.decision_function(X_scaled)
        iso_min = iso_decisions.min()
        iso_max = iso_decisions.max()
        if iso_max > iso_min:
            iso_scores = 1.0 - (iso_decisions - iso_min) / (iso_max - iso_min)
        else:
            iso_scores = np.zeros_like(iso_decisions)

        X_pca = self.pca.transform(X_scaled)
        X_reconstructed = self.pca.inverse_transform(X_pca)
        recon_errors = np.mean((X_scaled - X_reconstructed) ** 2, axis=1)
        recon_min = recon_errors.min()
        recon_max = recon_errors.max()
        if recon_max > recon_min:
            recon_scores = (recon_errors - recon_min) / (recon_max - recon_min)
        else:
            recon_scores = np.zeros_like(recon_errors)

        return 0.5 * iso_scores + 0.5 * recon_scores

    def _rule_based_score_and_types(
        self,
        feature_dict: Dict[str, Any],
    ) -> tuple[float, List[AnomalyType]]:
        score = 0.0
        types: List[AnomalyType] = []

        if feature_dict.get("is_unknown_device", 0) == 1.0:
            score += 0.15
            types.append(AnomalyType.ABNORMAL_BEHAVIOR)

        if feature_dict.get("is_refunded", 0) == 1.0:
            score += 0.15
            types.append(AnomalyType.SUSPICIOUS_REFUND)

        if feature_dict.get("customer_failed_count", 0) >= 3:
            score += 0.15
            if AnomalyType.BURST_FAILED_PAYMENTS not in types:
                types.append(AnomalyType.BURST_FAILED_PAYMENTS)

        if feature_dict.get("is_failed", 0) == 1.0:
            score += 0.1
            if AnomalyType.BURST_FAILED_PAYMENTS not in types:
                types.append(AnomalyType.BURST_FAILED_PAYMENTS)

        velocity_5min = feature_dict.get("velocity_5min", 0.0)
        velocity_1hr = feature_dict.get("velocity_1hr", 0.0)
        if velocity_5min >= 3:
            score += 0.2
            if AnomalyType.BURST_FAILED_PAYMENTS not in types:
                types.append(AnomalyType.BURST_FAILED_PAYMENTS)
        elif velocity_1hr >= 10:
            score += 0.15
            if AnomalyType.ABNORMAL_BEHAVIOR not in types:
                types.append(AnomalyType.ABNORMAL_BEHAVIOR)

        amount_ratio = feature_dict.get("amount_ratio_customer", 1.0)
        if amount_ratio > 10.0:
            score += 0.25
            types.append(AnomalyType.ABNORMAL_PAYMENT)
        elif amount_ratio > 3.0:
            score += 0.2
            types.append(AnomalyType.AMOUNT_MISMATCH)

        zscore = abs(feature_dict.get("customer_amount_zscore", 0.0))
        if zscore > 3.0:
            score += 0.2
            if AnomalyType.AMOUNT_MISMATCH not in types:
                types.append(AnomalyType.AMOUNT_MISMATCH)

        if feature_dict.get("is_late_night", 0) == 1.0:
            score += 0.05
            if AnomalyType.UNUSUAL_TIMING not in types:
                types.append(AnomalyType.UNUSUAL_TIMING)

        return min(score, 1.0), types

    def _classify_anomaly(self, score: float, feature_dict: Dict[str, Any]) -> List[AnomalyType]:
        types: List[AnomalyType] = []
        if score >= 0.9:
            types.append(AnomalyType.ABNORMAL_BEHAVIOR)
        elif score >= 0.8:
            types.append(AnomalyType.ABNORMAL_PAYMENT)
        else:
            types.append(AnomalyType.UNUSUAL_TIMING)

        if feature_dict.get("customer_amount_zscore", 0) > 2.0:
            types.append(AnomalyType.AMOUNT_MISMATCH)
        if feature_dict.get("is_unknown_device", 0) == 1.0:
            types.append(AnomalyType.ABNORMAL_BEHAVIOR)
        if feature_dict.get("is_refunded", 0) == 1.0:
            types.append(AnomalyType.SUSPICIOUS_REFUND)
        if feature_dict.get("has_nearby_duplicate", 0) == 1.0:
            types.append(AnomalyType.DUPLICATE_TRANSACTION)
        return types

    def _explain(self, score: float, anomaly_types: List[AnomalyType], feature_dict: Dict[str, Any]) -> str:
        parts = []
        if AnomalyType.ABNORMAL_BEHAVIOR in anomaly_types:
            parts.append("highly abnormal behavior pattern")
        elif AnomalyType.ABNORMAL_PAYMENT in anomaly_types:
            parts.append("abnormal payment pattern")
        elif AnomalyType.UNUSUAL_TIMING in anomaly_types:
            parts.append("unusual transaction pattern")

        if AnomalyType.AMOUNT_MISMATCH in anomaly_types:
            parts.append("amount significantly deviates from customer history")
        if AnomalyType.SUSPICIOUS_REFUND in anomaly_types:
            parts.append("suspicious refund pattern detected")
        if AnomalyType.DUPLICATE_TRANSACTION in anomaly_types:
            parts.append("near-duplicate transaction detected")
        if AnomalyType.MISSING_TRANSACTION in anomaly_types:
            parts.append("missing transaction anomaly detected")
        if AnomalyType.SETTLEMENT_MISMATCH in anomaly_types:
            parts.append("settlement amount mismatch detected")
        if feature_dict.get("is_unknown_device", 0) == 1.0:
            parts.append("transaction from unknown device")
        if feature_dict.get("is_failed", 0) == 1.0:
            parts.append("transaction failed")
        if feature_dict.get("is_late_night", 0) == 1.0:
            parts.append("transaction at unusual hour")
        return "; ".join(parts) if parts else "No anomalies detected"

    def extract_features(
        self,
        transactions: List[Transaction],
        customers: Dict[str, Customer],
    ) -> List[Dict[str, Any]]:
        self._transactions = transactions
        self._customers = customers
        X, feature_dicts, transaction_ids = self.feature_extractor.extract(transactions, customers)
        self._feature_dicts = feature_dicts
        self._transaction_ids = transaction_ids
        return feature_dicts

    def detect_anomalies(
        self,
        features: List[Dict[str, Any]],
    ) -> List[AnomalyDetectionResult]:
        if not features:
            return []

        self._fit(features)

        if self.fitted:
            ml_scores = self._score(features)
        else:
            ml_scores = np.zeros(len(features))

        results: List[AnomalyDetectionResult] = []

        for i, (ml_score, feature_dict) in enumerate(zip(ml_scores, features)):
            txn_id = self._transaction_ids[i] if i < len(self._transaction_ids) else f"unknown_{i}"

            rule_score, rule_types = self._rule_based_score_and_types(feature_dict)
            combined_score = max(rule_score, float(ml_score))
            is_anomaly = bool(combined_score >= self.score_threshold)

            if is_anomaly:
                ml_types = self._classify_anomaly(combined_score, feature_dict)
                anomaly_types = list(dict.fromkeys(rule_types + ml_types))
            else:
                anomaly_types = []

            explanation = self._explain(combined_score, anomaly_types, feature_dict)
            confidence = combined_score if is_anomaly else max(1.0 - combined_score, 0.0)

            result = AnomalyDetectionResult(
                transaction_id=txn_id,
                is_anomaly=is_anomaly,
                anomaly_score=float(np.clip(combined_score, 0.0, 1.0)),
                anomaly_types=anomaly_types,
                detection_method="isolation_forest_pca_ensemble_rule_based",
                confidence=float(np.clip(confidence, 0.0, 1.0)),
                features=feature_dict,
                explanation=explanation,
            )
            results.append(result)
            self._anomaly_results[txn_id] = result

        if self.repository and self.repository.available:
            self.repository.save_anomaly_results(results)

        return results

    def load_anomaly_results(self) -> List[AnomalyDetectionResult]:
        if not self.repository or not self.repository.available:
            return []
        results = self.repository.load_anomaly_results()
        self._anomaly_results = {r.transaction_id: r for r in results}
        return results

    def get_anomaly_score(self, transaction_id: str) -> Optional[float]:
        result = self._anomaly_results.get(transaction_id)
        return result.anomaly_score if result else None

    def get_anomalies_by_customer(self, customer_id: str) -> List[AnomalyDetectionResult]:
        txn_ids = {t.transaction_id for t in self._transactions if t.customer_id == customer_id}
        return [r for r in self._anomaly_results.values() if r.transaction_id in txn_ids]

    def get_anomalies_by_merchant(self, merchant_id: str) -> List[AnomalyDetectionResult]:
        txn_ids = {t.transaction_id for t in self._transactions if t.merchant_id == merchant_id}
        return [r for r in self._anomaly_results.values() if r.transaction_id in txn_ids]

    def get_all_anomaly_results(self) -> Dict[str, AnomalyDetectionResult]:
        return dict(self._anomaly_results)
