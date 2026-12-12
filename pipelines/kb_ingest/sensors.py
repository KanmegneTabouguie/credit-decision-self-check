"""R2 sensor: auto-refresh a document's partition when its PDF changes (or appears) in R2.

Polls the guidelines prefix, compares each object's ETag to a cursor, and requests materialisation of
the matching partition for any new/changed registered document. A truly new document still needs a
partition key added in documents.py (static partitions); this handles refreshes of known ones.
"""

import json

import dagster as dg

from .documents import DOCS

PREFIX = "credit-decision-self-check/guidelines/"
_KEY_TO_PART = {str(cfg["r2_key"]): key for key, cfg in DOCS.items()}

kb_ingest_job = dg.define_asset_job(
    "kb_ingest_job", selection=dg.AssetSelection.groups("kb_ingest")
)


@dg.sensor(job=kb_ingest_job, minimum_interval_seconds=300, required_resource_keys={"r2"})  # type: ignore[misc]
def r2_guidelines_sensor(context: dg.SensorEvaluationContext) -> object:
    cursor = json.loads(context.cursor) if context.cursor else {}
    current = context.resources.r2.etags(PREFIX)
    requests = []
    for key, etag in current.items():
        part = _KEY_TO_PART.get(key)
        if part and cursor.get(key) != etag:
            requests.append(dg.RunRequest(partition_key=part, run_key=f"{part}:{etag}"))
    context.update_cursor(json.dumps(current))
    if not requests:
        unknown = [k for k in current if k not in _KEY_TO_PART]
        msg = "no new/changed registered guideline PDFs"
        if unknown:
            msg += f"; {len(unknown)} unregistered PDF(s) in R2 (add a partition in documents.py)"
        return dg.SkipReason(msg)
    return requests
