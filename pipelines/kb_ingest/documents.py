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
    "2018-06": {
        "source": "EBA/GL/2018/06 Guidelines on management of non-performing and forborne exposures",
        "r2_key": "credit-decision-self-check/guidelines/eba-gl-2018-06-npe-forborne.pdf",
        "keywords": (
            "non-performing",
            "forborne",
            "forbearance",
            "past due",
            "unlikely to pay",
            "impaired",
            "workout",
            "restructuring",
            "credit obligation",
        ),
    },
    "2025-01-esg": {
        "source": "EBA/GL/2025/01 Guidelines on the management of ESG risks",
        "r2_key": "credit-decision-self-check/guidelines/eba-gl-2025-01-esg-risks.pdf",
        "keywords": (
            "esg",
            "environmental",
            "climate",
            "transition risk",
            "sustainab",
            "creditworthiness",
            "credit risk",
            "borrower",
        ),
    },
    "eu-ai-act": {
        "source": "EU AI Act - Regulation (EU) 2024/1689",
        "r2_key": "credit-decision-self-check/guidelines/eu-ai-act-2024-1689.pdf",
        "keywords": (
            "creditworthiness",
            "credit score",
            "credit scoring",
            "high-risk",
            "human oversight",
            "natural persons",
            "annex iii",
            "financial services",
        ),
    },
    "acpr-octroi": {
        "source": "ACPR - Notice de conformite aux orientations EBA sur l'octroi et le suivi des prets",
        "r2_key": "credit-decision-self-check/guidelines/acpr-notice-octroi-prets.pdf",
        # French doc; keywords are accent-free and matched accent-insensitively (see processing._fold).
        "keywords": (
            "credit",
            "octroi",
            "emprunteur",
            "pret",
            "risque",
            "remboursement",
            "solvabilite",
            "garantie",
        ),
    },
    "bdf-cotation": {
        "source": "Banque de France - Code de conduite de l'activite de cotation",
        "r2_key": "credit-decision-self-check/guidelines/bdf-code-conduite-cotation.pdf",
        "keywords": (
            "cotation",
            "credit",
            "entreprise",
            "risque",
            "solvabilite",
            "defaillance",
            "contrepartie",
            "analyse",
        ),
    },
}

DOC_KEYS = list(DOCS.keys())
