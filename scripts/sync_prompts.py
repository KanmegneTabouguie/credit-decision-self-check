"""Opt-in: mirror the Git prompt registry into Langfuse Prompt Management (the #5 project).

Git stays the source of truth; this makes the prompts visible / editable / A-B-able in Langfuse,
versioned, carrying the Git identity (git_version + git_hash in config). Idempotent: a prompt whose
'production' content already matches Git is skipped (no version spam on re-run).
Run: uv run --extra trace python scripts/sync_prompts.py
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT), str(_ROOT / "src")]

from langfuse import get_client

from credit_decision_self_check.prompts import langfuse_payloads


def main() -> None:
    client = get_client()
    for payload in langfuse_payloads():
        name = str(payload["name"])
        text = payload["prompt"]
        current = None
        with contextlib.suppress(Exception):
            current = client.get_prompt(name, label="production", cache_ttl_seconds=0)
        if current is not None and getattr(current, "prompt", None) == text:
            print(f"unchanged: {name}")
            continue
        client.create_prompt(**payload)  # type: ignore[arg-type]
        print(f"synced: {name}")
    client.flush()


if __name__ == "__main__":
    main()
