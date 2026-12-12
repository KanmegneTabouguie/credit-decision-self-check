"""Tracing adapters. The app emits SPANS ONLY; the LiteLLM gateway owns generations (logged once).

Default is NoopTrace. LangfuseTrace is used only when enabled AND the langfuse SDK is installed
(the `trace` extra), so CI (which installs neither) stays offline. A short-lived run must flush()
before exit or the batched spans are never sent.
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

    def flush(self) -> None:
        return None


class LangfuseTrace:
    """Spans only (no generations). Best-effort; falls back to a no-op span on any SDK mismatch."""

    def __init__(self, client: Any) -> None:
        self._client = client

    @contextmanager
    def span(self, name: str) -> Iterator[None]:
        try:
            ctx = self._client.start_as_current_observation(name=name, as_type="span")
        except Exception:
            yield
            return
        with ctx:
            yield

    def flush(self) -> None:
        try:
            self._client.flush()
        except Exception:
            return None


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
        from langfuse import Langfuse

        client = Langfuse(public_key=public_key, secret_key=secret_key, host=host)
    except Exception:
        return NoopTrace()
    return LangfuseTrace(client)
