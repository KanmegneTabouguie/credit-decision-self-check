"""Tracing adapters. The app emits SPANS ONLY; the LiteLLM gateway owns generations (logged once).

Default is NoopTrace. LangfuseTrace is used only when enabled AND the langfuse SDK is installed
(the `trace` extra), so CI (which installs neither) stays offline.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from ..application.ports import TracePort


class NoopTrace:
    @contextmanager
    def span(self, name: str) -> Iterator[None]:
        yield


class LangfuseTrace:
    """Spans only (no generations). Best-effort; falls back to a no-op span on any SDK mismatch."""

    def __init__(self, client: Any) -> None:
        self._client = client

    @contextmanager
    def span(self, name: str) -> Iterator[None]:
        try:
            ctx = self._client.start_as_current_span(name=name)
        except Exception:
            yield
            return
        with ctx:
            yield


def build_tracer(
    *,
    enabled: bool,
    host: str,
    public_key: str,
    secret_key: str,
) -> TracePort:
    if not enabled or not public_key or not secret_key:
        return NoopTrace()
    try:
        from langfuse import get_client

        client = get_client(public_key=public_key)
    except Exception:
        return NoopTrace()
    return LangfuseTrace(client)
