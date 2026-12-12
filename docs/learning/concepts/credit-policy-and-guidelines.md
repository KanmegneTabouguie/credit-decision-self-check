# Credit policy as config + EBA guidelines (cited-only)

An analyst consults two different things: the institution's *hard rules* (binding) and the regulator's
*guidelines* (reference). #5 keeps those two cleanly separate - one is a code veto, the other is
cited text that can never change a verdict.

## Hard policy = a configurable code VETO

`data/credit_policy.json` is the institution's structured policy:

| Key | Value here | Enforced as |
|-----|-----------|-------------|
| `min_age_months` | 12 | ABSTAIN if `age_days < min_age_months * 30` (`rules.decide` step 5) |
| `excluded_naf_prefixes` | `["92"]` (gambling) | NO_GO if NAF starts with an excluded prefix (`decide` step 2) |
| `exposure_ceiling_eur` | 50000 | `human_approval` if exposure over ceiling (`rules.route`) |
| `auto_allowed_concerns` | `["low","medium"]` | only these let the v2 agent act alone (`route`) |

It is loaded by `infrastructure/policy.py::load_credit_policy` (it strips the `_note` field, then
builds a frozen `CreditPolicy`). It is config, not hard-code: `tests/test_policy.py` proves a
different `min_age_months` flips a company to ABSTAIN, and that removing the excluded prefix flips
CASINO CO from NO_GO back to GO. The policy is passed into both `decide` and `route`, so the same JSON
governs the verdict and the autonomy routing.

| Instruction | Why | Alternative / trade-off |
|-------------|-----|-------------------------|
| Policy in `data/credit_policy.json`, loaded into a frozen `CreditPolicy` | a credit officer can change thresholds without touching code; the values are reviewable in Git | hard-coding in `rules.py` is simpler but couples policy changes to code deploys and review |
| Enforced in `decide`/`route`, not in a prompt | the veto is deterministic and testable; a model cannot be argued out of it | a model-read policy is more flexible but is exactly the thing a high-risk domain must not rely on |

## EBA guidelines = cited-only reference text

The soft, narrative guidance (EBA/GL/2020/06 on loan origination and monitoring) is handled as
*transparency*, never as authority:

- **Source of truth** is the PDF in shared-infra Cloudflare R2. `scripts/ingest_guidelines.py` pulls
  it, slides a 700-char window over the normalised text, keeps only credit-relevant passages
  (keyword-filtered: "creditworthiness", "micro and small enterprises", "borrower", ...), dedupes, and
  commits up to 40 chunks to `data/guidelines/eba-gl-2020-06.chunks.json`.
- **Runtime + CI need neither R2 nor the PDF**: the committed JSON is the corpus.
  `infrastructure/guidelines.py::FileGuidelineRetriever` does deterministic lexical top-k (word
  overlap, no embeddings) and returns only snippets that actually overlap the query.
- **Cited-only**: `test_guidelines.py::test_assessment_cites_guidelines_without_changing_verdict`
  proves the verdict stays `GO` whether or not snippets are attached. The draft prompt
  (`litellm_llm.py::_guidelines_block`) asks the model to cite a given guideline, never to derive a
  verdict from it.

Why lexical, not embeddings: that is deliberate. True embedding/pgvector retrieval + Recall@K eval is
project #10's competency; #5 stays light on purpose (the file's own docstring says so).

## The institution-grade framing

Put together: "an analyst would consult the tools (registry, BODACC, sanctions) AND the guidelines".
The tools feed the deterministic verdict; the policy is the hard veto; the EBA text is cited context.
Three different authority levels, kept separate so the binding ones are code and the advisory one is
never load-bearing.

## Where to look
`data/credit_policy.json`, `infrastructure/policy.py`, `domain/rules.py` (`decide`, `route`),
`scripts/ingest_guidelines.py`, `data/guidelines/eba-gl-2020-06.chunks.json`,
`infrastructure/guidelines.py`, `application/engine.py` (`GUIDELINE_QUERY`, `retrieve_guidelines`),
`tests/test_policy.py`, `tests/test_guidelines.py`. Decisions: AD6, AD7, AD9.
