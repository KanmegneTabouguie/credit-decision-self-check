"""The KB document registry: one entry per guideline PDF (in shared-infra R2).

Adding a document to the knowledge base = add an entry here + drop its PDF in R2, then materialise its
partition. Each keyword filter keeps only the credit-relevant passages (a small, focused corpus).
"""

from __future__ import annotations

DOCS: dict[str, dict[str, object]] = {
    "2020-06": {
        "source": "EBA/GL/2020/06 Guidelines on loan origination and monitoring",
        "r2_key": "credit-decision-self-check/guidelines/eba-gl-2020-06-loan-origination-monitoring.pdf",
        "keywords": (
            "creditworthiness",
            "micro and small enterprises",
            "medium-sized",
            "borrower",
            "credit decision",
            "assessment of the borrower",
            "information and data",
            "sources of repayment",
        ),
    },
    "2016-07": {
        "source": "EBA/GL/2016/07 Guidelines on the application of the definition of default",
        "r2_key": "credit-decision-self-check/guidelines/eba-gl-2016-07-definition-of-default.pdf",
        "keywords": (
            "default",
            "past due",
            "days past due",
            "unlikeliness to pay",
            "obligor",
            "credit obligation",
            "distressed restructuring",
            "indications of unlikeliness",
        ),
    },
}

DOC_KEYS = list(DOCS.keys())
