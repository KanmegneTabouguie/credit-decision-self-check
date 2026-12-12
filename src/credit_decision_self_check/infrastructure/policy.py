"""Load the institution's structured credit policy (the hard, code-enforced rules) from config."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..domain.models import CreditPolicy


def load_credit_policy(path: Path) -> CreditPolicy:
    data: Any = json.loads(path.read_text(encoding="utf-8"))
    data.pop("_note", None)
    return CreditPolicy(**data)
