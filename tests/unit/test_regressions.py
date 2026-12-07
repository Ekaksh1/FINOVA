"""Regression tests for the pipeline endpoint and critical-risk actions."""
import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.state import pipeline_state
from src.engine.controller_tool import ControllerTool
from src.engine.data_engine import FinancialDataEngine
from src.llm_agent import TrueLLMAgentController
from src.persistence.async_repository import get_repository


class _NoRepository:
    available = False


@pytest.fixture
def client():
    app.dependency_overrides[get_repository] = lambda: _NoRepository()
    pipeline_state.is_running = False
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
    pipeline_state.is_running = False


def _run(client):
    return client.post("/api/v1/pipeline/run", json={"n_transactions": 200})


def test_pipeline_run_succeeds(client):
    response = _run(client)
    assert response.status_code == 200, response.text
    assert response.json()["transactions_processed"] >= 200


def test_pipeline_runs_without_llm_agent(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError("no LLM")

    monkeypatch.setattr(TrueLLMAgentController, "for_provider", unavailable)
    assert _run(client).status_code == 200


def test_failed_run_does_not_lock_pipeline(client, monkeypatch):
    def boom(self):
        raise RuntimeError("boom")

    monkeypatch.setattr(FinancialDataEngine, "initialize", boom)
    assert _run(client).status_code == 500
    assert pipeline_state.is_running is False
    assert _run(client).status_code == 500  # not 409


def test_critical_recommendation_can_be_acted_on():
    data_engine = FinancialDataEngine(seed=42, n_transactions=50)
    data_engine.initialize()
    tool = ControllerTool(data_engine=data_engine)
    txn_id = data_engine.transactions[0].transaction_id

    result = tool.act(txn_id, "block_and_investigate")

    assert result["status"] == "blocked"
    assert result["alert_id"]
    assert result["approval_id"]
