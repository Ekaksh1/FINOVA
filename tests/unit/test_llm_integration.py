import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.api.state import PipelineState, pipeline_state
from src.llm_agent.agent_controller import TrueLLMAgentController
from src.llm_agent.models import EventKind, StreamEvent
from src.llm_agent.reasoning_loop import ReasoningTurnResult


class TestPipelineStateLLMIntegration:
    def test_pipeline_state_has_true_llm_agent_field(self):
        state = PipelineState()
        assert hasattr(state, "true_llm_agent")
        assert state.true_llm_agent is None

    def test_pipeline_state_update_true_llm_agent(self):
        state = PipelineState()
        mock_agent = MagicMock()
        state.update(true_llm_agent=mock_agent)
        assert state.true_llm_agent is mock_agent


class TestTrueLLMAgentControllerFactory:
    def test_for_provider_ollama_returns_controller(self):
        controller = TrueLLMAgentController.for_provider(
            "ollama", model="llama3.2"
        )
        assert isinstance(controller, TrueLLMAgentController)
        assert controller.model_info.provider == "ollama"
        assert controller.model_info.model == "llama3.2"

    def test_for_provider_case_insensitive(self):
        controller = TrueLLMAgentController.for_provider("OLLAMA", model="llama3.2")
        assert controller.model_info.provider == "ollama"

    def test_for_provider_invalid_raises(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            TrueLLMAgentController.for_provider("invalid_provider")

    def test_bind_tool_controller_stores_repository(self):
        controller = TrueLLMAgentController.for_provider("ollama")
        mock_tool = MagicMock()
        mock_tool.repository = MagicMock()
        mock_tool.repository.available = True
        controller.bind_tool_controller(mock_tool)
        assert controller._repository is mock_tool.repository

    @pytest.mark.asyncio
    async def test_stream_investigate_yields_events(self):
        controller = TrueLLMAgentController.for_provider("ollama")

        async def fake_stream(*args, **kwargs):
            yield StreamEvent(kind=EventKind.THOUGHT, content="thinking...")
            yield StreamEvent(kind=EventKind.CONTENT, content="answer")
            yield StreamEvent(kind=EventKind.FINISHED)

        controller._loop.stream_events = fake_stream
        events = []
        async for event in controller.stream_investigate("test query"):
            events.append(event)

        assert len(events) == 3
        assert events[0].kind == EventKind.THOUGHT
        assert events[1].kind == EventKind.CONTENT
        assert events[2].kind == EventKind.FINISHED

    @pytest.mark.asyncio
    async def test_investigate_returns_turn_result(self):
        controller = TrueLLMAgentController.for_provider("ollama")

        async def fake_run(*args, **kwargs):
            return ReasoningTurnResult(
                thought="I will check transactions",
                content="Found 3 anomalies",
                tool_calls_executed=[{"name": "run_anomaly_analysis"}],
                tool_results=[{"status": "ok"}],
                turns_taken=1,
                finished=True,
            )

        controller._loop.run = fake_run
        result = await controller.investigate("analyze transactions")
        assert result.thought == "I will check transactions"
        assert result.content == "Found 3 anomalies"
        assert result.turns_taken == 1


class TestAIControllerRouterLLMIntegration:
    @pytest.fixture(autouse=True)
    def setup_state(self):
        pipeline_state.true_llm_agent = None
        yield
        pipeline_state.true_llm_agent = None

    def test_investigate_uses_true_llm_agent_when_available(self):
        from src.api.main import app

        mock_agent = MagicMock()
        mock_result = MagicMock()
        mock_result.thought = "reasoning"
        mock_result.content = "answer"
        mock_result.tool_calls_executed = [{"name": "t1"}]
        mock_result.tool_results = [{"ok": True}]
        mock_agent.investigate = AsyncMock(return_value=mock_result)

        pipeline_state.true_llm_agent = mock_agent

        client = TestClient(app)
        response = client.post(
            "/api/v1/ai/investigate",
            json={"query": "test query", "transaction_ids": ["TX_001"]},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["reasoning"] == "reasoning"
        assert data["summary"] == "answer"
        assert data["successful_tools"] == 1
        assert data["failed_tools"] == 0

    def test_investigate_returns_404_when_no_agent(self):
        from src.api.main import app

        pipeline_state.true_llm_agent = None

        client = TestClient(app)
        response = client.post(
            "/api/v1/ai/investigate",
            json={"query": "test"},
        )
        assert response.status_code == 404
        detail = response.json()
        assert "not available" in detail.get("detail", "")

    def test_explain_uses_true_llm_agent(self):
        from src.api.main import app

        mock_agent = MagicMock()
        mock_result = MagicMock()
        mock_result.thought = "thinking"
        mock_result.content = "This transaction is high risk"
        mock_agent.investigate = AsyncMock(return_value=mock_result)

        pipeline_state.true_llm_agent = mock_agent

        client = TestClient(app)
        response = client.post("/api/v1/ai/explain/TX_001")

        assert response.status_code == 200
        data = response.json()
        assert data["transaction_id"] == "TX_001"
        assert data["explanation"] == "This transaction is high risk"

    def test_recommend_uses_true_llm_agent(self):
        from src.api.main import app

        mock_agent = MagicMock()
        mock_result = MagicMock()
        mock_result.thought = "thinking"
        mock_result.content = "block_and_investigate"
        mock_agent.investigate = AsyncMock(return_value=mock_result)

        pipeline_state.true_llm_agent = mock_agent

        client = TestClient(app)
        response = client.post("/api/v1/ai/recommend/TX_001")

        assert response.status_code == 200
        data = response.json()
        assert data["transaction_id"] == "TX_001"
        assert data["recommendation"] == "block_and_investigate"

    def test_verify_uses_true_llm_agent(self):
        from src.api.main import app

        mock_agent = MagicMock()
        mock_result = MagicMock()
        mock_result.thought = "thinking"
        mock_result.content = "successful"
        mock_agent.investigate = AsyncMock(return_value=mock_result)

        pipeline_state.true_llm_agent = mock_agent

        client = TestClient(app)
        response = client.post("/api/v1/ai/verify/TX_001?action_taken=block")

        assert response.status_code == 200
        data = response.json()
        assert data["transaction_id"] == "TX_001"
        assert data["action_taken"] == "block"
        assert data["outcome"] == "successful"

    def test_stream_endpoint_returns_sse(self):
        from src.api.main import app

        async def fake_stream(query):
            yield StreamEvent(kind=EventKind.THOUGHT, content="thinking", provider="ollama", model="llama3.2")
            yield StreamEvent(kind=EventKind.FINISHED, provider="ollama", model="llama3.2")

        mock_agent = MagicMock()
        mock_agent.stream_investigate = fake_stream
        pipeline_state.true_llm_agent = mock_agent

        client = TestClient(app)
        response = client.post(
            "/api/v1/ai/investigate/stream",
            json={"query": "stream test"},
        )

        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = response.content.decode()
        assert "event: thought" in body
        assert "event: finished" in body

    def test_stream_endpoint_returns_error_when_no_agent(self):
        from src.api.main import app

        pipeline_state.true_llm_agent = None

        client = TestClient(app)
        response = client.post(
            "/api/v1/ai/investigate/stream",
            json={"query": "stream test"},
        )

        assert response.status_code == 200
        body = response.content.decode()
        assert "event: error" in body


class TestPipelineRouterLLMIntegration:
    @pytest.fixture(autouse=True)
    def setup_state(self):
        pipeline_state.data_engine = None
        pipeline_state.recon_engine = None
        pipeline_state.anomaly_detector = None
        pipeline_state.risk_engine = None
        pipeline_state.controller_tool = None
        pipeline_state.true_llm_agent = None
        pipeline_state.anomaly_results = []
        pipeline_state.risk_assessments = []
        pipeline_state.reconciliation_summary = None
        pipeline_state.audit_entries = []
        pipeline_state.tool_calls = []
        pipeline_state.is_running = False
        yield
        pipeline_state.data_engine = None
        pipeline_state.true_llm_agent = None
        pipeline_state.is_running = False

    def test_run_pipeline_wires_true_llm_agent(self):
        import inspect
        from src.api.routers.pipeline import run_pipeline_async

        source = inspect.getsource(run_pipeline_async)
        assert "TrueLLMAgentController.for_provider" in source
        assert "bind_tool_controller" in source
        assert "true_llm_agent" in source

        from src.api.state import PipelineState
        state = PipelineState()
        assert hasattr(state, "true_llm_agent")


class TestDashboardSessionState:
    def test_session_state_defaults_include_true_llm_agent(self):
        from src.dashboard.app import init_session_state
        import streamlit as st

        init_session_state()
        assert "true_llm_agent" in st.session_state
        assert st.session_state.true_llm_agent is None
