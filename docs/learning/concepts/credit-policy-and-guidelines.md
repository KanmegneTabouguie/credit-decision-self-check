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

- **Source of truth** are guideline PDFs in shared-infra Cloudflare R2. The corpus is **seven
  documents**: EBA/GL/2020/06 (loan origination), EBA/GL/2016/07 (definition of default), EBA/GL/2018/06
  (non-performing & forborne exposures), EBA/GL/2025/01 (ESG risks), the EU AI Act (Reg (EU) 2024/1689),
  and two French sources - an ACPR notice on loan origination and the Banque de France cotation code of
  conduct. A **Dagster pipeline** (`pipelines/kb_ingest/`, partitioned per document - see
  [MISSION-006](../missions/MISSION-006/mission.md) and AD18) pulls each from R2, parses it
  (`PyPDFLoader`), chunks + keyword-filters (accent-insensitive, so the French docs match) + dedupes it
  (a pure, unit-tested stage), embeds it through the LiteLLM gateway and upserts into a **pgvector**
  store (`langchain-postgres` PGVector, collection `eba_guidelines`) on the shared-infra Postgres. Each
  run is a per-document refresh (delete the source's old chunks, then load) so re-chunking converges;
  embedding is batched + throttled because the shared Azure embedding tier is rate-limited.
- **Runtime** does a real semantic top-k:
  `infrastructure/langchain_guidelines.py::LangChainPgVectorGuidelines.retrieve` embeds the query and
  runs a pgvector cosine search, returning cited snippets. **CI/offline** sets no `DATABASE_URL`, so
  guidelines are disabled and nothing is cited (`test_no_retriever_means_no_citations`); the live RAG
  is an opt-in `online` test against the real store.
- **Cited-only**: the online test asserts the verdict stays `GO` whether or not snippets are attached.
  The draft prompt (`litellm_llm.py::_guidelines_block`) asks the model to cite a given guideline,
  never to derive a verdict from it.

Why a real vector DB (and LangChain): this is the one place LangChain earns its keep per the framework
rubric (its loaders/splitters/vector stores shine for RAG), kept behind `GuidelinePort` so the core
never imports it. The earlier build was committed-JSON + lexical top-k; AD17 supersedes it with
pgvector once the corpus grew past one document and semantic recall mattered.

## The institution-grade framing

Put together: "an analyst would consult the tools (registry, BODACC, sanctions) AND the guidelines".
The tools feed the deterministic verdict; the policy is the hard veto; the EBA text is cited context.
Three different authority levels, kept separate so the binding ones are code and the advisory one is
never load-bearing.

## Where to look
`data/credit_policy.json`, `infrastructure/policy.py`, `domain/rules.py` (`decide`, `route`),
`pipelines/kb_ingest/` (the Dagster ingestion pipeline), `infrastructure/langchain_guidelines.py`
(`LangChainPgVectorGuidelines`), `app.py::_build_guidelines`, `application/engine.py`
(`GUIDELINE_QUERY`, `retrieve_guidelines`), `tests/test_policy.py`, `tests/test_guidelines.py`.
Decisions: AD6, AD7, AD9, AD17 (pgvector/LangChain RAG).
