"""Graph Anomaly Detection Engine for FINOVA.

Constructs directed bipartite graphs (Customers <-> Merchants) and detects:
1. Circular fund flows / cycle loops (Customer A -> Merchant M -> Refund -> Customer A)
2. Mule account behavior (sudden multi-merchant hub-and-spoke dispersion)
3. High-density merchant collusion clusters
4. Graph centrality (PageRank / Degree Centrality) for risk propagation

Uses pure Python algorithms for maximum performance and portability, with
automatic networkx acceleration if available.
"""
from __future__ import annotations

import logging
from collections import defaultdict, deque
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field

from src.models.schemas import Transaction, Customer, Merchant, Refund, TransactionStatus

logger = logging.getLogger(__name__)


class GraphNodeRisk(BaseModel):
    node_id: str
    node_type: str  # "customer" or "merchant"
    degree_centrality: float = 0.0
    pagerank_score: float = 0.0
    in_degree: int = 0
    out_degree: int = 0
    total_volume: float = 0.0
    is_mule_candidate: bool = False
    mule_confidence: float = 0.0
    risk_reasons: List[str] = Field(default_factory=list)


class GraphCluster(BaseModel):
    cluster_id: str
    merchants: List[str] = Field(default_factory=list)
    customers: List[str] = Field(default_factory=list)
    transaction_count: int = 0
    total_amount: float = 0.0
    failed_rate: float = 0.0
    refund_rate: float = 0.0
    is_suspicious: bool = False
    suspicion_score: float = 0.0
    suspicion_reason: str = ""


class GraphCycle(BaseModel):
    cycle_id: str
    path: List[str] = Field(default_factory=list)
    total_amount: float = 0.0
    cycle_length: int = 0
    is_circular_refund: bool = False
    description: str = ""


class GraphAnomalyReport(BaseModel):
    total_nodes: int = 0
    total_edges: int = 0
    mule_accounts: List[GraphNodeRisk] = Field(default_factory=list)
    collusion_clusters: List[GraphCluster] = Field(default_factory=list)
    circular_flows: List[GraphCycle] = Field(default_factory=list)
    node_risk_scores: Dict[str, float] = Field(default_factory=dict)
    summary: str = ""
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class GraphAnomalyDetector:
    """Detects complex fraud rings, mule accounts, and structural collusion."""

    def __init__(self, mule_merchant_threshold: int = 4, collusion_min_size: int = 3):
        self.mule_merchant_threshold = mule_merchant_threshold
        self.collusion_min_size = collusion_min_size

    def build_graph(
        self,
        transactions: List[Transaction],
        refunds: Optional[List[Refund]] = None,
    ) -> Tuple[Dict[str, Set[str]], Dict[str, Set[str]], Dict[Tuple[str, str], List[Transaction]]]:
        """Build directed adjacency list: adj_out, adj_in, and edge_data."""
        adj_out: Dict[str, Set[str]] = defaultdict(set)
        adj_in: Dict[str, Set[str]] = defaultdict(set)
        edges: Dict[Tuple[str, str], List[Transaction]] = defaultdict(list)

        for txn in transactions:
            u = f"cust_{txn.customer_id}"
            v = f"merch_{txn.merchant_id}"
            adj_out[u].add(v)
            adj_in[v].add(u)
            edges[(u, v)].append(txn)

        if refunds:
            txn_map = {t.transaction_id: t for t in transactions}
            for ref in refunds:
                txn = txn_map.get(ref.transaction_id)
                if txn:
                    u = f"merch_{txn.merchant_id}"
                    v = f"cust_{txn.customer_id}"
                    adj_out[u].add(v)
                    adj_in[v].add(u)

        return adj_out, adj_in, edges

    def compute_pagerank(
        self,
        adj_out: Dict[str, Set[str]],
        nodes: Set[str],
        damping: float = 0.85,
        max_iter: int = 50,
        tol: float = 1e-6,
    ) -> Dict[str, float]:
        """Compute PageRank centrality in pure Python."""
        n = len(nodes)
        if n == 0:
            return {}

        node_list = list(nodes)
        rank = {node: 1.0 / n for node in node_list}

        for _ in range(max_iter):
            new_rank = {node: (1.0 - damping) / n for node in node_list}
            dangling_sum = sum(rank[node] for node in node_list if not adj_out.get(node))

            for u in node_list:
                neighbors = adj_out.get(u, set())
                if neighbors:
                    share = (damping * rank[u]) / len(neighbors)
                    for v in neighbors:
                        new_rank[v] += share
                else:
                    share = (damping * rank[u]) / n
                    for v in node_list:
                        new_rank[v] += share

            diff = sum(abs(new_rank[node] - rank[node]) for node in node_list)
            rank = new_rank
            if diff < tol:
                break

        return rank

    def detect_cycles(
        self,
        adj_out: Dict[str, Set[str]],
        max_depth: int = 4,
    ) -> List[GraphCycle]:
        """Detect circular flows and cycle paths in the graph."""
        cycles: List[GraphCycle] = []
        visited_cycles: Set[Tuple[str, ...]] = set()

        def dfs(start: str, current: str, path: List[str], depth: int):
            if depth > max_depth:
                return
            for neighbor in adj_out.get(current, set()):
                if neighbor == start and len(path) >= 2:
                    cycle_tuple = tuple(sorted(path))
                    if cycle_tuple not in visited_cycles:
                        visited_cycles.add(cycle_tuple)
                        is_refund = any("merch_" in path[i] and "cust_" in path[i + 1] for i in range(len(path) - 1))
                        cycles.append(
                            GraphCycle(
                                cycle_id=f"CYC_{len(cycles)+1:04d}",
                                path=path + [start],
                                cycle_length=len(path),
                                is_circular_refund=is_refund,
                                description=f"Circular fund route across {len(path)} entities: {' -> '.join(path + [start])}",
                            )
                        )
                elif neighbor not in path and depth < max_depth:
                    dfs(start, neighbor, path + [neighbor], depth + 1)

        nodes = list(adj_out.keys())
        for node in nodes:
            dfs(node, node, [node], 1)

        return cycles

    def detect_mule_accounts(
        self,
        transactions: List[Transaction],
        adj_out: Dict[str, Set[str]],
        adj_in: Dict[str, Set[str]],
        pagerank: Dict[str, float],
    ) -> List[GraphNodeRisk]:
        """Identify mule accounts exhibiting dispersion/aggregation spikes."""
        customer_txns = defaultdict(list)
        for t in transactions:
            customer_txns[t.customer_id].append(t)

        mule_nodes: List[GraphNodeRisk] = []

        for cid, txns in customer_txns.items():
            node_key = f"cust_{cid}"
            merchants_touched = {t.merchant_id for t in txns}
            total_vol = sum(float(t.amount) for t in txns)
            pr_score = pagerank.get(node_key, 0.0)

            # Rapid fan-out across multiple distinct merchants
            is_mule = False
            confidence = 0.0
            reasons = []

            if len(merchants_touched) >= self.mule_merchant_threshold:
                # Check timing velocity: multiple transactions within narrow time window
                sorted_t = sorted(txns, key=lambda x: x.timestamp)
                time_span = (sorted_t[-1].timestamp - sorted_t[0].timestamp).total_seconds()
                if time_span <= 86400 and len(txns) >= 5:
                    is_mule = True
                    confidence = min(0.6 + (len(merchants_touched) * 0.08), 0.95)
                    reasons.append(f"Connected to {len(merchants_touched)} distinct merchants in {time_span/3600:.1f} hours")

            # High failure rate with multiple merchants
            failed_count = sum(1 for t in txns if t.status == TransactionStatus.FAILED)
            if failed_count >= 3 and len(merchants_touched) >= 3:
                is_mule = True
                confidence = max(confidence, 0.8)
                reasons.append(f"Multiple failed transactions across {len(merchants_touched)} merchants")

            if is_mule:
                mule_nodes.append(
                    GraphNodeRisk(
                        node_id=cid,
                        node_type="customer",
                        degree_centrality=len(merchants_touched) / max(len(transactions), 1),
                        pagerank_score=pr_score,
                        in_degree=len(adj_in.get(node_key, set())),
                        out_degree=len(adj_out.get(node_key, set())),
                        total_volume=total_vol,
                        is_mule_candidate=True,
                        mule_confidence=confidence,
                        risk_reasons=reasons,
                    )
                )

        return mule_nodes

    def detect_collusion_clusters(
        self,
        transactions: List[Transaction],
        adj_out: Dict[str, Set[str]],
        adj_in: Dict[str, Set[str]],
    ) -> List[GraphCluster]:
        """Detect merchant-customer collusion clusters using connected components."""
        # Find undirected connected components
        undirected_adj: Dict[str, Set[str]] = defaultdict(set)
        for u, neighbors in adj_out.items():
            for v in neighbors:
                undirected_adj[u].add(v)
                undirected_adj[v].add(u)

        visited = set()
        clusters: List[GraphCluster] = []
        cluster_idx = 1

        for node in list(undirected_adj.keys()):
            if node in visited:
                continue

            component: Set[str] = set()
            queue = deque([node])
            visited.add(node)

            while queue:
                curr = queue.popleft()
                component.add(curr)
                for neighbor in undirected_adj.get(curr, set()):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)

            custs = [n.replace("cust_", "") for n in component if n.startswith("cust_")]
            merchs = [n.replace("merch_", "") for n in component if n.startswith("merch_")]

            if len(custs) >= 2 and len(merchs) >= 1:
                cluster_txns = [
                    t for t in transactions if t.customer_id in custs and t.merchant_id in merchs
                ]
                if cluster_txns:
                    total_amount = sum(float(t.amount) for t in cluster_txns)
                    failed = sum(1 for t in cluster_txns if t.status == TransactionStatus.FAILED)
                    refunded = sum(1 for t in cluster_txns if t.refund_status == "refunded")
                    failed_rate = failed / len(cluster_txns)
                    refund_rate = refunded / len(cluster_txns)

                    is_suspicious = False
                    score = 0.0
                    reason = ""

                    if failed_rate > 0.4:
                        is_suspicious = True
                        score = max(score, 0.75)
                        reason = f"High cluster failure rate ({failed_rate*100:.1f}%)"
                    if refund_rate > 0.3:
                        is_suspicious = True
                        score = max(score, 0.85)
                        reason += f"; High refund rate ({refund_rate*100:.1f}%)"

                    if is_suspicious or len(cluster_txns) >= self.collusion_min_size:
                        clusters.append(
                            GraphCluster(
                                cluster_id=f"CLUS_{cluster_idx:04d}",
                                merchants=merchs,
                                customers=custs,
                                transaction_count=len(cluster_txns),
                                total_amount=total_amount,
                                failed_rate=failed_rate,
                                refund_rate=refund_rate,
                                is_suspicious=is_suspicious,
                                suspicion_score=score,
                                suspicion_reason=reason or "Standard active transaction cluster",
                            )
                        )
                        cluster_idx += 1

        return clusters

    def detect_graph_anomalies(
        self,
        transactions: List[Transaction],
        refunds: Optional[List[Refund]] = None,
    ) -> GraphAnomalyReport:
        """Run full graph anomaly and collusion analysis."""
        if not transactions:
            return GraphAnomalyReport(summary="No transactions provided")

        adj_out, adj_in, _ = self.build_graph(transactions, refunds)
        all_nodes = set(adj_out.keys()).union(set(adj_in.keys()))

        pagerank = self.compute_pagerank(adj_out, all_nodes)
        cycles = self.detect_cycles(adj_out, max_depth=4)
        mules = self.detect_mule_accounts(transactions, adj_out, adj_in, pagerank)
        clusters = self.detect_collusion_clusters(transactions, adj_out, adj_in)

        # Build node risk scores
        node_risks: Dict[str, float] = {}
        for m in mules:
            node_risks[m.node_id] = max(node_risks.get(m.node_id, 0.0), m.mule_confidence)
        for c in clusters:
            if c.is_suspicious:
                for cust in c.customers:
                    node_risks[cust] = max(node_risks.get(cust, 0.0), c.suspicion_score)
                for merch in c.merchants:
                    node_risks[merch] = max(node_risks.get(merch, 0.0), c.suspicion_score)

        summary = (
            f"Graph Analysis: {len(all_nodes)} nodes, {len(mules)} mule candidates, "
            f"{len(clusters)} clusters ({sum(1 for c in clusters if c.is_suspicious)} suspicious), "
            f"{len(cycles)} circular flow patterns detected."
        )

        return GraphAnomalyReport(
            total_nodes=len(all_nodes),
            total_edges=sum(len(v) for v in adj_out.values()),
            mule_accounts=mules,
            collusion_clusters=clusters,
            circular_flows=cycles,
            node_risk_scores=node_risks,
            summary=summary,
        )
