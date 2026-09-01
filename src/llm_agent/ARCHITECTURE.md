# True LLM Agent Controller — Architecture & Implementation Guide

## Overview

The True LLM Agent Controller is a **provider-agnostic reasoning engine** that implements the ReAct (Reason + Act) pattern with live Chain-of-Thought streaming. It supports dynamic function-calling across OpenAI, Anthropic, and local models via Ollama.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     TrueLLMAgentController                              │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                      ReasoningLoop                                 │  │
│  │  ┌─────────┐    ┌──────────┐    ┌────────────┐    ┌───────────┐  │  │
│  │  │  Turn 1 │───►│  Turn 2  │───►│  Turn 3    │───►│  Finish   │  │  │
│  │  └────┬────┘    └────┬─────┘    └─────┬──────┘    └───────────┘  │  │
│  │       │              │                │                            │  │
│  └───────┼──────────────┼────────────────┼────────────────────────────┘  │
│          │              │                │                                │
│  ┌───────▼──────────────▼────────────────▼────────────────────────────┐  │
│  │                      LLMProvider (stream)                           │  │
│  │  ┌─────────┐    ┌────────────┐    ┌────────────┐                   │  │
│  │  │  OpenAI │    │  Anthropic │    │   Ollama   │                   │  │
│  │  └─────────┘    └────────────┘    └────────────┘                   │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │                      ToolRegistry                                  │  │
│  │  ┌────────────────┐  ┌──────────────┐  ┌──────────────────────┐  │  │
│  │  │ get_transaction │  │ calculate_risk│  │ run_anomaly_analysis │  │  │
│  │  └────────────────┘  └──────────────┘  └──────────────────────┘  │  │
│  └────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

## Core Design Principles

### 1. Thought vs Content Decoupling

The key architectural insight is that **thought tokens** (Chain-of-Thought, reasoning) are a separate channel from **content tokens** (the final answer). This is normalised across all providers:

| Provider  | Thought Mechanism                    | Normalised Event        |
|-----------|--------------------------------------|-------------------------|
| OpenAI    | `delta.reasoning_content` (o1/o3)    | `EventKind.THOUGHT`     |
| Anthropic | `thinking_delta.thinking`            | `EventKind.THOUGHT`     |
| Ollama    | `<think>…</think>` inline tags       | `EventKind.THOUGHT`     |

All providers emit the same `StreamEvent` vocabulary, so the reasoning loop is identical regardless of which model is running.

### 2. Streaming Thought Tokens

The `ReasoningLoop.stream_events()` method yields every event as it arrives:
- `EventKind.THOUGHT` → render in a "thinking" panel (real-time)
- `EventKind.CONTENT` → render in the answer panel
- `EventKind.TOOL_CALL` → execute the function call
- `EventKind.TOOL_RESULT` → feed result back to the model

This means the user sees the model's reasoning *as it happens*, providing transparency into the agent's decision-making process.

### 3. Model-Agnostic Architecture

Switching providers requires changing only a single string:

```python
# Use Ollama (free, local)
agent = TrueLLMAgentController.for_provider("ollama", model="llama3.2")

# Use OpenAI
agent = TrueLLMAgentController.for_provider("openai", model="gpt-4o-mini")

# Use Anthropic with extended thinking
agent = TrueLLMAgentController.for_provider("anthropic", model="claude-sonnet-4-20250514",
                                             thinking_budget_tokens=10000)
```

The `create_provider()` factory function reads defaults from `config/settings.py`, so configuration is centralized.

### 4. Dynamic Function Calling

The `ToolRegistry` introspects any Python object (like `ControllerTool`) and automatically:
1. Discovers all public methods
2. Builds JSON Schema parameters from type annotations and docstrings
3. Dispatches incoming `ToolCall` objects to the correct handler

No manual schema writing is required — just `agent.bind_tool_controller(tool)`.

### 5. Cost Efficiency

- **Ollama** runs entirely locally for free — no API keys, no usage costs
- **OpenAI** offers `gpt-4o-mini` for cheap inference
- **Anthropic** has extended thinking for complex reasoning tasks
- The factory pattern lets you switch between free and paid models at runtime

## Module Structure

```
src/llm_agent/
├── __init__.py              # Public API exports
├── models.py                # Normalised StreamEvent vocabulary
├── streaming.py             # <think> tag extractor for local models
├── tool_registry.py         # Dynamic function-calling dispatch
├── reasoning_loop.py        # ReAct loop with thought streaming
├── agent_controller.py      # High-level orchestrator
├── factory.py               # Provider factory
├── demo.py                  # Interactive demo script
└── providers/
    ├── __init__.py          # Provider exports
    ├── base.py              # Abstract LLMProvider
    ├── openai_provider.py   # OpenAI streaming adapter
    ├── anthropic_provider.py # Anthropic streaming adapter
    └── ollama_provider.py   # Ollama streaming adapter
```

## The ReAct Loop in Detail

Each turn of the reasoning loop follows these steps:

```
┌─────────────────────────────────────────────────────────────────────┐
│  1. ASSEMBLE                                                        │
│     messages = history + user_query                                 │
│     tools = registry.get_schemas()                                  │
│                                                                     │
│  2. STREAM                                                          │
│     async for event in provider.stream(messages, tools, system):    │
│                                                                     │
│  3. CLASSIFY                                                        │
│     ├── THOUGHT → buffer, render live                               │
│     ├── CONTENT → buffer, render live                               │
│     ├── TOOL_CALL_DELTA → accumulate fragments                     │
│     └── FINISHED → mark turn complete                              │
│                                                                     │
│  4. DISPATCH (if tool calls pending)                                │
│     for tc in pending_calls:                                        │
│       result = await registry.dispatch(tc)                          │
│       messages.append(tool_result_message)                          │
│     → Go to step 1 (next turn)                                      │
│                                                                     │
│  5. FINISH (if no tool calls)                                       │
│     Return ReasoningTurnResult                                      │
└─────────────────────────────────────────────────────────────────────┘
```

## Streaming Implementation

The `StreamingThinkExtractor` is a character-level state machine that handles `<think>` tags split across token boundaries:

```
States:
  text        — emitting normal content
  open_probe  — saw '<', deciding if it's '<think>'
  thinking    — inside a thought block
  close_probe — saw '<' while thinking, deciding on '</think>'
```

It holds back the last 7 characters of each feed to confirm or refute a tag match, guaranteeing tags split across token boundaries are never mangled.

## Usage Examples

### Basic Investigation

```python
from src.llm_agent import TrueLLMAgentController

agent = TrueLLMAgentController.for_provider("ollama", model="llama3.2")
agent.bind_tool_controller(controller_tool)

result = await agent.investigate("What are the high-risk transactions?")
print(result.thought)   # Full chain-of-thought
print(result.content)  # Final answer
```

### Streaming to a UI

```python
async for event in agent.stream_investigate("Analyze transaction TX_12345"):
    if event.kind == EventKind.THOUGHT:
        ui.thinking_panel.append(event.content)
    elif event.kind == EventKind.CONTENT:
        ui.answer_panel.append(event.content)
    elif event.kind == EventKind.TOOL_CALL:
        ui.tool_panel.show_call(event.tool_call)
```

### With Callbacks

```python
from src.llm_agent import ReasoningCallbacks

callbacks = ReasoningCallbacks(
    on_thought=lambda text: print(f"Thinking: {text}"),
    on_tool_call=lambda tc: print(f"Calling: {tc.name}"),
    on_tool_result=lambda r: print(f"Result: {r}"),
)
agent.set_callbacks(callbacks)
```

## Running the Demo

```bash
# With Ollama (free, local)
python -m src.llm_agent.demo --provider ollama --model llama3.2

# With a single query
python -m src.llm_agent.demo --provider ollama --model llama3.2 \
    --query "Find all high-risk transactions and recommend actions"

# With OpenAI
python -m src.llm_agent.demo --provider openai --model gpt-4o-mini

# With Anthropic
python -m src.llm_agent.demo --provider anthropic --model claude-sonnet-4-20250514
```

## Integration with Existing FINOVA Pipeline

The agent integrates with the existing `ControllerTool` which already provides:
- `get_transaction`, `search_transactions` — Data access
- `calculate_risk`, `run_anomaly_analysis` — ML analysis
- `create_alert`, `request_human_approval` — Action execution
- `run_reconciliation`, `generate_financial_summary` — Reporting

All tool calls are automatically audited and persisted to Supabase when configured.

## Provider Configuration

Set in `.env.local` or environment variables:

```bash
# For OpenAI
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-...

# For Anthropic
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-20250514
LLM_API_KEY=sk-ant-...

# For Ollama (no API key needed)
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
```

## Extending with Custom Tools

```python
def get_market_data(symbol: str) -> dict:
    """Fetch current market data for a stock symbol."""
    # Your implementation here
    return {"symbol": symbol, "price": 150.0}

agent._loop._registry.register_function(
    name="get_market_data",
    handler=get_market_data,
    description="Fetch current market data for a stock symbol",
)
```
