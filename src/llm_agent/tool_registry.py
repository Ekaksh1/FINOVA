"""Tool registry for dynamic function-calling dispatch.

The registry is the bridge between the LLM's ``tool_call`` output and the actual
Python handlers. It turns ``ControllerTool`` (or any object) into a set of
``ToolSpec`` objects that providers can send as JSON schemas, and it dispatches
incoming ``ToolCall`` objects to the right handler at execution time.
"""
from __future__ import annotations

import inspect
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from .models import ToolCall, ToolSpec


@dataclass
class RegisteredTool:
    """A tool that has been introspected and registered."""
    spec: ToolSpec
    bound_method: Callable


class ToolRegistry:
    """Dynamic tool registry that introspects handler signatures to build JSON schemas.

    Usage::

        registry = ToolRegistry()
        registry.register_object(controller_tool)  # auto-discovers all public methods
        registry.register_function("my_tool", my_handler, description="...")

        # Get schemas for the LLM
        schemas = [t.spec.to_schema() for t in registry.tools.values()]

        # Dispatch a tool call
        result = await registry.dispatch(tool_call)
    """

    def __init__(self):
        self._tools: dict[str, RegisteredTool] = {}

    @property
    def tools(self) -> dict[str, RegisteredTool]:
        return dict(self._tools)

    def register_function(
        self,
        name: str,
        handler: Callable,
        description: str,
        parameters: Optional[dict] = None,
    ) -> None:
        """Register a single function as a callable tool."""
        if parameters is None:
            parameters = self._introspect_signature(handler)
        spec = ToolSpec(
            name=name,
            description=description,
            parameters=parameters,
            handler=handler,
        )
        self._tools[name] = RegisteredTool(spec=spec, bound_method=handler)

    def register_object(self, obj: Any, prefix: str = "") -> None:
        """Auto-register all public methods on an object as tools.

        Skips dunder methods and private methods. Uses docstrings as descriptions.
        """
        for attr_name in dir(obj):
            if attr_name.startswith("_"):
                continue
            method = getattr(obj, attr_name)
            if not callable(method):
                continue
            tool_name = f"{prefix}{attr_name}" if prefix else attr_name
            description = (method.__doc__ or "").strip().split("\n")[0] or f"Execute {tool_name}"
            parameters = self._introspect_signature(method)
            spec = ToolSpec(
                name=tool_name,
                description=description,
                parameters=parameters,
                handler=method,
            )
            self._tools[tool_name] = RegisteredTool(spec=spec, bound_method=method)

    def get_schemas(self) -> list[ToolSpec]:
        """Return all registered tool specs for sending to the LLM."""
        return [t.spec for t in self._tools.values()]

    async def dispatch(self, tool_call: ToolCall) -> dict:
        """Execute a tool call and return a serialisable result dict."""
        name = tool_call.name
        if name not in self._tools:
            return {"error": f"Unknown tool: {name}"}

        handler = self._tools[name].bound_method
        arguments = tool_call.parse_arguments()

        try:
            if inspect.iscoroutinefunction(handler):
                result = await handler(**arguments)
            else:
                result = handler(**arguments)
            return self._serialise_result(result)
        except Exception as exc:
            return {"error": str(exc), "tool": name, "arguments": arguments}

    def _serialise_result(self, result: Any) -> dict:
        """Convert a handler result to a JSON-safe dict."""
        if isinstance(result, dict):
            return {k: self._serialise_value(v) for k, v in result.items()}
        if hasattr(result, "model_dump"):
            return result.model_dump(mode="json")
        if isinstance(result, (list, tuple)):
            return {"items": [self._serialise_value(v) for v in result]}
        return {"result": self._serialise_value(result)}

    def _serialise_value(self, value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            return {k: self._serialise_value(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self._serialise_value(v) for v in value]
        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")
        if hasattr(value, "value"):
            return value.value
        return str(value)

    def _introspect_signature(self, func: Callable) -> dict:
        """Build a JSON-Schema ``parameters`` object from a function signature."""
        sig = inspect.signature(func)
        properties: dict = {}
        required: list[str] = []

        for param_name, param in sig.parameters.items():
            if param_name in ("self", "cls"):
                continue
            ptype = self._python_type_to_json(param.annotation)
            properties[param_name] = {"type": ptype}
            if param.default is inspect.Parameter.empty:
                required.append(param_name)
            else:
                properties[param_name]["default"] = param.default

        schema: dict = {
            "type": "object",
            "properties": properties,
        }
        if required:
            schema["required"] = required
        return schema

    def _python_type_to_json(self, annotation: Any) -> str:
        """Map Python annotations to JSON-Schema type strings."""
        if annotation is inspect.Parameter.empty:
            return "string"
        mapping = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            list: "array",
            dict: "object",
        }
        return mapping.get(annotation, "string")
