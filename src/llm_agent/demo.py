"""Demo script for the True LLM Agent Controller.

Run with Ollama (free, local):
    python -m src.llm_agent.demo --provider ollama --model llama3.2

Run with OpenAI:
    python -m src.llm_agent.demo --provider openai --model gpt-4o-mini

Run with Anthropic:
    python -m src.llm_agent.demo --provider anthropic --model claude-sonnet-4-20250514

The demo:
1. Sets up the existing FINOVA pipeline (data engine, anomaly detection, risk engine).
2. Wraps the ControllerTool in the TrueLLMAgentController.
3. Runs an interactive agent session with streaming thought display.
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from config.settings import settings
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.controller_tool import ControllerTool
from src.engine.data_engine import FinancialDataEngine
from src.engine.reconciliation import ReconciliationEngine
from src.engine.risk_engine import RiskEngine
from src.llm_agent import TrueLLMAgentController
from src.llm_agent.reasoning_loop import ReasoningCallbacks
from src.persistence.supabase_repository import SupabaseRepository


def build_pipeline():
    """Set up the FINOVA pipeline and return a configured ControllerTool."""
    repository = None
    if settings.SUPABASE_ENABLED:
        try:
            repository = SupabaseRepository()
        except Exception:
            pass

    data_engine = FinancialDataEngine(seed=42, n_transactions=200, repository=repository)
    data_engine.initialize()

    recon_engine = ReconciliationEngine(data_engine=data_engine, repository=repository)
    recon_engine.run_full_reconciliation()

    detector = AnomalyDetector(contamination=0.05, score_threshold=0.7, repository=repository)
    features = detector.extract_features(data_engine.transactions, data_engine._customer_index)
    detector.detect_anomalies(features)

    risk_engine = RiskEngine(data_engine=data_engine, repository=repository)
    for txn in data_engine.transactions:
        anomaly = detector.get_all_anomaly_results().get(txn.transaction_id)
        recon_map = {m.transaction_id: m.status.value for m in recon_engine.get_matches()}
        recon_status = recon_map.get(txn.transaction_id)
        risk_engine.calculate_risk_score(txn, anomaly, recon_status)
    risk_engine.save_assessments()

    return ControllerTool(
        data_engine=data_engine,
        reconciliation_engine=recon_engine,
        anomaly_detector=detector,
        risk_engine=risk_engine,
        repository=repository,
    )


async def interactive_session(agent: TrueLLMAgentController):
    """Run an interactive agent session with streaming thoughts."""
    print("\n" + "=" * 70)
    print("  FINOVA True LLM Agent Controller — Interactive Session")
    print("=" * 70)
    print(f"  Provider: {agent.model_info.provider}")
    print(f"  Model:    {agent.model_info.model}")
    print(f"  Thoughts: {'streaming' if agent.model_info.supports_thoughts else 'N/A'}")
    print("=" * 70)
    print("\nCommands:")
    print("  /quit  — Exit")
    print("  /clear — Clear conversation history")
    print("  /tools — List available tools")
    print()

    while True:
        try:
            query = input("\033[94mYou>\033[0m ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not query:
            continue
        if query == "/quit":
            break
        if query == "/clear":
            agent.clear_history()
            print("History cleared.")
            continue
        if query == "/tools":
            for name in agent._loop._registry.tools:
                print(f"  - {name}")
            continue

        print("\n\033[90m--- Thinking ---\033[0m")

        thought_parts: list[str] = []
        content_parts: list[str] = []

        def on_thought(text: str):
            thought_parts.append(text)
            print(f"\033[90m{text}\033[0m", end="", flush=True)

        def on_content(text: str):
            content_parts.append(text)

        callbacks = ReasoningCallbacks(
            on_thought=on_thought,
            on_content=on_content,
        )
        agent.set_callbacks(callbacks)

        result = await agent.investigate(query)

        print("\n\033[90m--- End Thinking ---\033[0m")

        if result.thought:
            print(f"\n\033[93m[Chain-of-Thought Summary]\033[0m {len(result.thought)} chars reasoned")

        if result.tool_calls_executed:
            print(f"\033[93m[Tools Called]\033[0m {len(result.tool_calls_executed)}")
            for tc in result.tool_calls_executed:
                print(f"  -> {tc['name']}({tc['arguments']})")

        if result.content:
            print(f"\n\033[92m[Agent]\033[0m {result.content}")
        else:
            print("\n\033[91m[Agent]\033[0m (No final answer produced)")

        if result.error:
            print(f"\n\033[91m[Error]\033[0m {result.error}")

        print(f"\n\033[90m(Turns: {result.turns_taken}, Tools: {len(result.tool_calls_executed)})\033[0m")


async def demo_query(agent: TrueLLMAgentController, query: str):
    """Run a single demo query and print the result."""
    print(f"\n\033[94mQuery:\033[0m {query}\n")

    thought_parts: list[str] = []

    def on_thought(text: str):
        thought_parts.append(text)
        print(f"\033[90m{text}\033[0m", end="", flush=True)

    agent.set_callbacks(ReasoningCallbacks(on_thought=on_thought))

    result = await agent.investigate(query)

    print("\n")
    if result.thought:
        print(f"\033[93m[Thought — {len(result.thought)} chars]\033[0m")
    if result.content:
        print(f"\033[92m[Answer]\033[0m {result.content}")
    if result.tool_calls_executed:
        print(f"\033[93m[Tools]\033[0m {', '.join(tc['name'] for tc in result.tool_calls_executed)}")
    print(f"\033[90m(Turns: {result.turns_taken})\033[0m")


async def main():
    parser = argparse.ArgumentParser(description="True LLM Agent Controller Demo")
    parser.add_argument("--provider", default="ollama", help="Provider: openai, anthropic, ollama")
    parser.add_argument("--model", default=None, help="Model name")
    parser.add_argument("--api-key", default=None, help="API key")
    parser.add_argument("--ollama-url", default="http://localhost:11434", help="Ollama base URL")
    parser.add_argument("--query", default=None, help="Run a single query instead of interactive mode")
    args = parser.parse_args()

    print(f"\nSetting up FINOVA pipeline...")
    tool_controller = build_pipeline()

    provider_kwargs = {}
    if args.provider == "ollama":
        provider_kwargs["base_url"] = args.ollama_url

    print(f"Initialising {args.provider} provider...")
    agent = TrueLLMAgentController.for_provider(
        provider_name=args.provider,
        model=args.model,
        api_key=args.api_key,
        **provider_kwargs,
    )
    agent.bind_tool_controller(tool_controller)

    if args.query:
        await demo_query(agent, args.query)
    else:
        await interactive_session(agent)

    tool_controller.flush_tool_calls()


if __name__ == "__main__":
    asyncio.run(main())
