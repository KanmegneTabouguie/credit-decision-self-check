# Langfuse observability (one project; each call logged once)

## The free-tier discipline

The Hobby plan has a shared ~50k-unit/month quota, so the architecture treats "each LLM call logged
exactly once" as a hard rule, not a nicety (AD12). Two decisions enforce it:

1. **One Langfuse project per product.** #5 has its own keys and dashboard; no cross-product mixing.
2. **Clear ownership of each telemetry type.** The LiteLLM gateway owns **generations** (the LLM
   calls, with cost). The app owns **spans only** - it never creates a generation, so nothing is
   double-counted.

## How the app emits spans (and only spans)

`infrastructure/langfuse_trace.py`:

- `NoopTrace` is the default - CI installs neither the SDK nor keys and stays offline.
- `LangfuseTrace.span` uses `start_as_current_observation(name=..., as_type="span")` - a span, never a
  generation. It is best-effort: any SDK mismatch falls back to a no-op yield.
- `build_tracer` returns `NoopTrace` unless `langfuse_enabled` and both keys are present; a missing SDK
  also degrades to `NoopTrace`.

`graph.py::assess` wraps the run and each node of interest in spans (`assess`, `draft`, `reflect`) and
calls `self._trace.flush()` before returning - a short-lived run would otherwise lose its batched
spans (the docstring calls this out).

## How identity reaches the generation

The app does not log the generation, but it still gets prompt-level attribution for free: the LiteLLM
adapters pass `metadata=<prompt identity>` on `litellm.completion` (see
[prompt-management](prompt-management.md)), so when the gateway records the generation, that metadata
rides along. Result: spans from the app + generations from the gateway, each logged once, joined by
the trace, with the prompt hash on the generation.

Eval runs are deliberately not traced by default (AD12) to avoid spending quota on CI/experiment
noise; the model-quality run in `evals/concern.py` is the one opt-in place that intentionally pushes
dataset runs + scores to Langfuse.

## Status in this repo

Wired and live-validated this session: the Reflexion assessments run against the gateway with
`LANGFUSE_ENABLED=true` emitted spans to the dedicated #5 project. There is still no *offline* test
exercising a live Langfuse (there cannot be): `tests/test_audit.py` and `tests/test_graph.py` run
against `NoopTrace`/`NullTrace`. Confirming single-count generations end to end in the dashboard is
the next practice step (see progress.md).

## Where to look
`infrastructure/langfuse_trace.py`, `infrastructure/settings.py` (`langfuse_*`),
`infrastructure/graph.py` (`span`, `flush`), the `metadata=` argument in the LiteLLM adapters,
`evals/concern.py`. Decisions: AD12. Cross-project: #2 LiteLLM-gateway + FinOps framing.
