"""Prompt registry: versioned identity (name/version/hash) attached to each generation."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from credit_decision_self_check.prompts import (
    DRAFT_SYSTEM,
    REGISTRY,
    Prompt,
    langfuse_payloads,
)


def test_every_prompt_has_name_version_and_stable_hash() -> None:
    for prompt in REGISTRY:
        assert prompt.name and prompt.version >= 1 and prompt.text
        assert len(prompt.hash) == 12
        # hash is a pure function of the text
        rebuilt = Prompt(name=prompt.name, version=prompt.version, text=prompt.text)
        assert rebuilt.hash == prompt.hash


def test_identity_shape() -> None:
    ident = DRAFT_SYSTEM.identity()
    assert ident["prompt_name"] == "credit.draft.system"
    assert ident["prompt_version"] == "1"
    assert ident["prompt_hash"] == DRAFT_SYSTEM.hash


def test_langfuse_payloads_mirror_the_registry() -> None:
    payloads = langfuse_payloads()
    assert len(payloads) == len(REGISTRY)
    names = {p["name"] for p in payloads}
    assert "credit.draft.system" in names
    for payload in payloads:
        assert payload["prompt"]
        assert payload["type"] == "text"
        assert "git_hash" in payload["config"]  # type: ignore[operator]


def test_hash_changes_with_text() -> None:
    a = Prompt(name="x", version=1, text="hello")
    b = Prompt(name="x", version=1, text="hello!")
    assert a.hash != b.hash


def test_draft_call_attaches_prompt_identity_metadata() -> None:
    from datetime import UTC, datetime

    from credit_decision_self_check.domain.models import (
        Assessment,
        CompanyStatus,
        Counterparty,
        Verdict,
    )
    from credit_decision_self_check.infrastructure.litellm_llm import LiteLLMLlm

    captured: dict[str, Any] = {}

    def fake_complete(**kwargs: Any) -> Any:
        captured.update(kwargs)
        message = SimpleNamespace(content="ok")
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    cp = Counterparty(
        siren="1",
        name="ACME",
        legal_form="SAS",
        age_days=3000,
        status=CompanyStatus.active,
        fetched_at=datetime(2026, 12, 12, tzinfo=UTC),
    )
    assessment = Assessment(assessment_id="x", verdict=Verdict.GO, counterparty=cp)
    LiteLLMLlm("tier-premium", "http://x", "k", complete=fake_complete).draft(assessment)

    meta = captured["metadata"]
    assert meta["prompt_name"] == "credit.draft.system"
    assert meta["prompt_version"] == "1"
    assert meta["prompt_hash"] == DRAFT_SYSTEM.hash
