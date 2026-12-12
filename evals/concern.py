"""Model-quality eval for the advisory `concern` (the Langfuse home; see docs/evaluation.md).

Source of truth = `concern_dataset.yaml` (versioned in Git, human-labelled). `run_concern_eval` is
offline and deterministic given an advisor (so the scoring is unit-tested with a scripted advisor).
`sync_and_run_langfuse` (opt-in, online) pushes the dataset to the dedicated #5 Langfuse project and
runs the real LiteLLM advisor over it: `uv run --extra trace python -m evals.concern`.
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from credit_decision_self_check.application.advisory import AdvisoryLayer
from credit_decision_self_check.application.ports import AdvisorPort, Assessor
from credit_decision_self_check.domain.models import AssessmentRequest, ConcernLevel

from .config import build_assessor
from .scorers import concern_agreement

DATASET_PATH = Path(__file__).with_name("concern_dataset.yaml")
DATASET_NAME = "credit-concern-05"


class ConcernItem(BaseModel):
    id: str
    query: str
    exposure: float | None = None
    label_concern: ConcernLevel
    rationale: str = ""


class ConcernItemResult(BaseModel):
    id: str
    predicted: ConcernLevel | None
    label: ConcernLevel
    agree: bool


class ConcernReport(BaseModel):
    items: list[ConcernItemResult]
    total: int
    agreement_rate: float


def load_concern_dataset() -> list[ConcernItem]:
    raw: Any = yaml.safe_load(DATASET_PATH.read_text(encoding="utf-8"))
    return [ConcernItem(**item) for item in raw]


def run_concern_eval(assessor: Assessor, advisor: AdvisorPort) -> ConcernReport:
    """Score advisor concern vs the human label (offline, deterministic given an advisor)."""
    layer = AdvisoryLayer(advisor, enabled=True)
    results: list[ConcernItemResult] = []
    for item in load_concern_dataset():
        assessment = assessor.assess(
            AssessmentRequest(query=item.query, exposure_amount=item.exposure)
        )
        predicted = layer.assess(assessment, item.exposure).concern_level
        results.append(
            ConcernItemResult(
                id=item.id,
                predicted=predicted,
                label=item.label_concern,
                agree=concern_agreement(predicted, item.label_concern),
            )
        )
    total = len(results)
    rate = sum(r.agree for r in results) / total if total else 0.0
    return ConcernReport(items=results, total=total, agreement_rate=rate)


def sync_and_run_langfuse() -> None:
    """Opt-in/online: sync the dataset to #5 Langfuse and run the real LiteLLM advisor."""
    import os

    from langfuse import get_client

    from credit_decision_self_check.infrastructure.litellm_advisor import LiteLLMAdvisor

    client = get_client()
    with contextlib.suppress(Exception):
        client.create_dataset(name=DATASET_NAME)
    for item in load_concern_dataset():
        with contextlib.suppress(Exception):
            client.create_dataset_item(
                dataset_name=DATASET_NAME,
                input={"query": item.query, "exposure": item.exposure},
                expected_output={"concern": item.label_concern.value, "rationale": item.rationale},
            )

    advisor = LiteLLMAdvisor(
        model=os.getenv("LITELLM_MODEL_TIER", "tier-premium"),
        base_url=os.getenv("LITELLM_BASE_URL", ""),
        api_key=os.getenv("LITELLM_API_KEY", ""),
    )
    report = run_concern_eval(build_assessor(), advisor)
    client.flush()
    print(
        f"concern agreement: {report.agreement_rate:.0%} over {report.total} items "
        f"(dataset '{DATASET_NAME}' synced to the #5 Langfuse project)"
    )


def main() -> None:
    sync_and_run_langfuse()


if __name__ == "__main__":
    main()
