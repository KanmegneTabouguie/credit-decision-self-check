# Prompt management (versioned Git registry + identity on every call)

## The question it answers

"Which prompt caused this generation?" In a regulated, observable system you must be able to point at
any LLM output and name the exact prompt text, version and hash behind it. #5 does that with a tiny
Git-native registry and by attaching the prompt identity to every LiteLLM call's metadata.

## The registry

`prompts.py` defines `Prompt(name, version, text)`, frozen, with:

- `hash` - `sha256(text)[:12]`, a pure function of the text (`test_hash_changes_with_text`);
- `identity()` - `{prompt_name, prompt_version, prompt_hash}`.

`REGISTRY` lists the five system prompts: `credit.draft.system`, `credit.critique.system`,
`credit.advisor.propose.system`, `credit.advisor.critique.system`, `credit.agent.system`. The rule
(in the module docstring): bump `version` on any wording change so version and hash move together
(`test_every_prompt_has_name_version_and_stable_hash`).

## Identity on every generation

Each LLM adapter passes the identity through as `metadata` on the `litellm.completion` call:

- `litellm_llm.py::LiteLLMLlm.draft` -> `DRAFT_SYSTEM.identity()`; `.critique` ->
  `CRITIQUE_SYSTEM.identity()`;
- `litellm_advisor.py::LiteLLMAdvisor` -> the two advisor prompt identities;
- `litellm_agent.py::LiteLLMAgentLlm.step` -> `AGENT_SYSTEM.identity()`.

`test_prompts.py::test_draft_call_attaches_prompt_identity_metadata` captures the kwargs of a fake
`complete` and asserts `metadata["prompt_name"] == "credit.draft.system"`, the version, and the hash.
Because the LiteLLM gateway owns the Langfuse generation (see
[langfuse-observability](langfuse-observability.md)), that metadata lands on the generation - so every
generation in Langfuse is traceable to the exact prompt identity.

## The optional Langfuse mirror (Git stays master)

`prompts.py::langfuse_payloads()` builds upsert payloads carrying the Git identity in `config`
(`git_version`, `git_hash`), pinned by `test_langfuse_payloads_mirror_the_registry`.
`scripts/sync_prompts.py` mirrors the registry into Langfuse Prompt Management, idempotently: it
fetches the current `production` prompt and **skips** if the content already matches Git
("unchanged: ..."), so re-running does not spam versions. Run with
`uv run --extra trace python scripts/sync_prompts.py`. Git remains the source of truth; Langfuse is a
visible, A/B-able mirror.

| Instruction | Why | Alternative / trade-off |
|-------------|-----|-------------------------|
| Prompts in a Git `Prompt` registry with name/version/hash | reviewable in PRs, part of the safety contract, diffable | Langfuse-as-master is editable in a UI but drifts from code review and from the deployed artifact |
| Attach `identity()` to each call's metadata | answers "which prompt caused this?" at the generation level | logging the full prompt text per call bloats traces and can leak; the hash is enough to pin identity |
| Idempotent upsert (skip if production matches) | re-running the sync is safe, no version spam | always-create is simpler but pollutes the prompt history |

## Where to look
`prompts.py` (`Prompt`, `REGISTRY`, `langfuse_payloads`), `infrastructure/litellm_llm.py`,
`litellm_advisor.py`, `litellm_agent.py` (the `metadata=` argument), `scripts/sync_prompts.py`,
`tests/test_prompts.py`. Decisions: AD11, AD12.
