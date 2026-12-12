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
    """Opt-in/online: sync the dataset to #5 Langfuse and run a real experiment (traces + scores)."""
    import os

    from langfuse import get_client
    from langfuse.experiment import Evaluation

    from credit_decision_self_check.infrastructure.litellm_advisor import LiteLLMAdvisor

    client = get_client()
    with contextlib.suppress(Exception):
        client.create_dataset(name=DATASET_NAME)
    for item in load_concern_dataset():
        with contextlib.suppress(Exception):
            client.create_dataset_item(
                dataset_name=DATASET_NAME,
                id=item.id,  # stable id -> upsert, so re-running does not duplicate items
                input={"query": item.query, "exposure": item.exposure},
                expected_output={"concern": item.label_concern.value, "rationale": item.rationale},
            )

    assessor = build_assessor()
    advisor = LiteLLMAdvisor(
        model=os.getenv("LITELLM_MODEL_TIER", "tier-premium"),
        base_url=os.getenv("LITELLM_BASE_URL", ""),
        api_key=os.getenv("LITELLM_API_KEY", ""),
    )
    layer = AdvisoryLayer(advisor, enabled=True)

    def task(*, item: Any, **_: Any) -> str:
        exposure = item.input.get("exposure")
        assessment = assessor.assess(
            AssessmentRequest(query=item.input["query"], exposure_amount=exposure)
        )
        concern = layer.assess(assessment, exposure).concern_level
        return concern.value if concern else "none"

    def concern_evaluator(*, output: Any, expected_output: Any = None, **_: Any) -> Evaluation:
        expected = (expected_output or {}).get("concern")
        return Evaluation(
            name="concern_agreement",
            value=1.0 if output == expected else 0.0,
            comment=f"predicted={output} expected={expected}",
        )

    dataset = client.get_dataset(DATASET_NAME)
    client.run_experiment(
        name="concern-advisor",
        run_name="concern-baseline",
        data=dataset.items,
        task=task,
        evaluators=[concern_evaluator],
    )
    client.flush()
    print(f"experiment 'concern-baseline' run on dataset '{DATASET_NAME}' ({len(dataset.items)} items)")


def main() -> None:
    sync_and_run_langfuse()


if __name__ == "__main__":
    main()
