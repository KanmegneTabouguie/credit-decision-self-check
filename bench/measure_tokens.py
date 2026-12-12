"""FinOps: measure the input-token cost of single-pass vs Reflexion vs the no-LLM pipeline.

Offline and deterministic: we count the tokens of the REAL prompts (tiktoken o200k_base) we
build; completion tokens are model-dependent and excluded. The quality side of the finding (does the
self-critique earn its cost?) needs the online suite + the advisory layer.
Run: uv run python bench/measure_tokens.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT), str(_ROOT / "src")]

import tiktoken

from credit_decision_self_check.domain.models import AssessmentRequest
from credit_decision_self_check.infrastructure.litellm_llm import critique_messages, draft_messages
from evals.config import build_assessor

MAX_ROUNDS = 2
_SAMPLE_DRAFT = "ACME SAS is active, grounded, no red flag; eligible for human review."


def _count(enc: tiktoken.Encoding, messages: list[dict[str, str]]) -> int:
    return sum(len(enc.encode(m["content"])) for m in messages)


def main() -> None:
    enc = tiktoken.get_encoding("o200k_base")
    assessment = build_assessor().assess(AssessmentRequest(query="ACME SAS"))
    draft = _count(enc, draft_messages(assessment))
    crit = _count(enc, critique_messages(assessment, _SAMPLE_DRAFT))

    rows = [
        ("no-LLM pipeline (DeterministicAssessor)", 0, 0),
        ("single-pass (draft only)", 1, draft),
        ("Reflexion, faithful (draft + 1 critique)", 2, draft + crit),
        (
            f"Reflexion, worst case (draft + {MAX_ROUNDS} critiques)",
            1 + MAX_ROUNDS,
            draft + MAX_ROUNDS * crit,
        ),
    ]

    lines = [
        "# FinOps: token cost by strategy (#5)",
        "",
        "Input tokens of the real prompts (tiktoken o200k_base), one assessment (ACME SAS, GO).",
        "Completion tokens are model-dependent and excluded. The no-LLM pipeline is the floor.",
        "",
        "| Strategy | LLM calls | Input tokens |",
        "|----------|-----------|--------------|",
    ]
    for name, calls, tokens in rows:
        lines.append(f"| {name} | {calls} | {tokens} |")
    lines += [
        "",
        f"draft prompt = {draft} tokens; critique prompt = {crit} tokens.",
        "",
        "## The honest reading",
        "The verdict is identical across all three (equivalence gate), so Reflexion buys **zero**",
        "on the decision; its cost is the extra critique call(s). Whether that is justified is a",
        "**quality** question (does the critique catch unfaithful drafts / justify abstention?),",
        "measured by the online suite and the advisory layer, not by tokens alone.",
    ]
    (_ROOT / "bench" / "TOKENS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
