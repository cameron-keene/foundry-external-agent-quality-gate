from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from functools import wraps
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

LOGGER = logging.getLogger(__name__)


def configure_tracing() -> None:
    connection_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    if not connection_string:
        return
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=connection_string)
    except (ImportError, RuntimeError) as exc:
        LOGGER.warning("Azure Monitor tracing is unavailable: %s", exc)


configure_tracing()
tracer = trace.get_tracer("external-agent-quality-gate")


def prompt_fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def genai_messages(
    messages: Sequence[tuple[str, str]], finish_reason: str | None = None
) -> str:
    """Serialize messages in the OpenTelemetry GenAI semantic-convention format."""
    items: list[dict[str, Any]] = []
    for role, content in messages:
        item: dict[str, Any] = {"role": role, "parts": [{"type": "text", "content": content}]}
        if finish_reason:
            item["finish_reason"] = finish_reason
        items.append(item)
    return json.dumps(items)


@contextmanager
def span(name: str, attributes: Mapping[str, Any] | None = None) -> Iterator[None]:
    with tracer.start_as_current_span(name) as active:
        for key, value in (attributes or {}).items():
            active.set_attribute(key, value)
        try:
            yield
        except Exception as exc:
            active.record_exception(exc)
            active.set_status(Status(StatusCode.ERROR, type(exc).__name__))
            raise
        else:
            active.set_status(Status(StatusCode.OK))


def traced_node(name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorate(function: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(function)
        def wrapper(state: Mapping[str, Any], *args: Any, **kwargs: Any) -> Any:
            attributes = {
                "demo.role": str(state.get("role", "unknown")),
                "demo.intent": str(state.get("intent", "classifying")),
                "langgraph.node": name,
            }
            with span(name, attributes):
                return function(state, *args, **kwargs)

        return wrapper

    return decorate
