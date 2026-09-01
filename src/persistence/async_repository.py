"""Async Supabase repository for use with FastAPI.

Wraps the synchronous Supabase client in asyncio.to_thread so that database
operations don't block the event loop. Falls back to in-memory storage when
Supabase is not configured, enabling fully local development.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Type, TypeVar

from config.settings import settings

T = TypeVar("T")


class AsyncSupabaseRepository:
    """Async wrapper around the synchronous Supabase client.

    All database operations are offloaded to a thread pool via
    ``asyncio.to_thread`` so they never block the FastAPI event loop.
    When Supabase is not configured, all methods return safe defaults,
    allowing the API to run entirely locally.
    """

    def __init__(self):
        self._sync = self._create_sync_repo()

    def _create_sync_repo(self):
        try:
            from src.persistence.supabase_repository import SupabaseRepository
            return SupabaseRepository()
        except Exception:
            return None

    @property
    def available(self) -> bool:
        return self._sync is not None and self._sync.available

    async def _run(self, fn, *args, **kwargs):
        """Offload a sync call to the thread pool."""
        if not self._sync:
            return None
        return await asyncio.to_thread(fn, *args, **kwargs)

    async def health_check(self) -> bool:
        """Check if the database connection is alive."""
        if not self.available:
            return False
        try:
            await self._run(self._sync.get_all, "transactions", limit=1)
            return True
        except Exception:
            return False

    async def save_transactions(self, transactions: list) -> list:
        return await self._run(self._sync.save_transactions, transactions) or []

    async def save_customers(self, customers: list) -> list:
        return await self._run(self._sync.save_customers, customers) or []

    async def save_merchants(self, merchants: list) -> list:
        return await self._run(self._sync.save_merchants, merchants) or []

    async def save_anomaly_results(self, results: list) -> list:
        return await self._run(self._sync.save_anomaly_results, results) or []

    async def save_risk_assessments(self, assessments: list) -> list:
        return await self._run(self._sync.save_risk_assessments, assessments) or []

    async def save_reconciliation_matches(self, matches: list) -> list:
        return await self._run(self._sync.save_reconciliation_matches, matches) or []

    async def save_audit_entries(self, entries: list) -> list:
        return await self._run(self._sync.save_audit_entries, entries) or []

    async def save_tool_calls(self, calls: list) -> list:
        return await self._run(self._sync.save_tool_calls, calls) or []

    async def get_all_transactions(self, limit: int = 1000, offset: int = 0, tenant_id: Optional[str] = None) -> list:
        rows = await self._run(self._sync.get_all, "transactions", tenant_id=tenant_id) or []
        return rows[offset:offset + limit]

    async def get_risk_assessment(self, transaction_id: str, tenant_id: Optional[str] = None) -> Optional[dict]:
        return await self._run(self._sync.get, "risk_assessments", transaction_id, "transaction_id")

    async def get_all_risk_assessments(self, limit: int = 1000, tenant_id: Optional[str] = None) -> list:
        rows = await self._run(self._sync.get_all, "risk_assessments", tenant_id=tenant_id) or []
        return rows[:limit]

    async def get_anomaly_result(self, transaction_id: str, tenant_id: Optional[str] = None) -> Optional[dict]:
        return await self._run(self._sync.get, "anomaly_results", transaction_id, "transaction_id")

    async def get_all_anomaly_results(self, limit: int = 1000, tenant_id: Optional[str] = None) -> list:
        rows = await self._run(self._sync.get_all, "anomaly_results", tenant_id=tenant_id) or []
        return rows[:limit]

    async def get_reconciliation_matches(self, limit: int = 1000, tenant_id: Optional[str] = None) -> list:
        rows = await self._run(self._sync.get_all, "reconciliation_matches", tenant_id=tenant_id) or []
        return rows[:limit]

    async def get_audit_entries(self, limit: int = 500, tenant_id: Optional[str] = None) -> list:
        rows = await self._run(self._sync.get_all, "audit_entries", tenant_id=tenant_id) or []
        return rows[:limit]

    async def get_tool_calls(self, limit: int = 500, tenant_id: Optional[str] = None) -> list:
        rows = await self._run(self._sync.get_all, "controller_tool_calls", tenant_id=tenant_id) or []
        return rows[:limit]

    async def load_transactions(self) -> list:
        return await self._run(self._sync.load_transactions) or []


async def get_repository() -> AsyncSupabaseRepository:
    """FastAPI dependency: yields an async repository instance."""
    repo = AsyncSupabaseRepository()
    return repo
