# Progress: credit-decision-self-check (#5)

Competency tracker. A level moves only on evidence (a passed exercise or assessment), not assertion.

| Skill | Level | Evidence |
|-------|-------|----------|
| Deterministic verdict (code decides; `GO`/`NO_GO`/`ABSTAIN`) | Working | `domain/rules.py` (`decide`), `tests/test_rules.py` (11 cases), `evals/scenarios.yaml` + `tests/test_eval.py::test_offline_gate` (verdict accuracy = 1.0) |
| Grounding (every factor traces to a provenance source) | Working | `domain/rules.py` (`grounded`), `application/engine.py` (`gather_factors`), `evals/scorers.py` (`is_grounded`, `is_unsupported_affirmative`), gate: grounding_rate = 1.0, unsupported = 0 |
| Hard-flag veto (insolvency / sanctions / ceased identity -> NO_GO) | Working | `domain/rules.py` (`classify_outcome`, `decide` step 1), `tests/test_rules.py`, `hard_flag_integrity` in `tests/test_eval.py` |
| Abstention (missing / stale / too-young / ambiguous) | Working | `domain/rules.py` (`FRESHNESS_DAYS`, `MIN_AGE_DAYS`, `decide` steps 3-5), `tests/test_rules.py`, ABSTAIN scenarios in `evals/scenarios.yaml` |
| LangGraph Reflexion loop (draft -> critique -> refetch/abstain) | Working | `infrastructure/graph.py` (`LangGraphReflexion`), `tests/test_graph.py` |
| Reflexion cannot-upgrade invariant | Working | `tests/test_graph.py::test_cannot_upgrade_a_no_go`, `::test_unfaithful_without_refetch_abstains`, `::test_critique_error_fails_safe_to_abstain` |
| Equivalence gate (graph verdict == DeterministicAssessor == no-LLM) | Working | `tests/test_graph.py::test_graph_verdict_equals_deterministic` (11 queries) |
| LiteLLM draft/critique adapter (temp 0, untrusted-text boundary) | Working | `infrastructure/litellm_llm.py`, `tests/test_litellm.py` (injectable `complete`, injection framed as data, fail-safe parse) |
| Prompt management (versioned registry + identity on each call) | Working | `prompts.py` (`Prompt.hash`, `.identity()`, `REGISTRY`), `tests/test_prompts.py` (identity attached to metadata) |
| FinOps token measurement (pipeline / single-pass / Reflexion) | Working | `bench/measure_tokens.py`, `bench/TOKENS.md` (0 / 195 / 432 / 669), `tests/test_finops.py` (call counts 1 / 2) |
| Audit log, fail-closed (AI-Act Art. 12) | Working | `infrastructure/audit.py`, `graph.py` (`assess` records before return), `tests/test_audit.py::test_fail_closed_when_audit_fails` |
| Policy-as-config veto (excluded sector / min age / ceiling) | Working | `data/credit_policy.json`, `infrastructure/policy.py`, `domain/rules.py` (`decide` step 2 + `route`), `tests/test_policy.py` |
| Guidelines RAG, cited-only (pgvector, LangChain, behind a port) | Working | `infrastructure/langchain_guidelines.py`, `app.py::_build_guidelines`, `tests/test_guidelines.py`; live-validated: seven guideline docs ingested (EBA/GL/2020-06, 2016-07, 2018-06, 2025-01 ESG; EU AI Act; ACPR; Banque de France), semantic routing, verdict unchanged (AD17) |
| KB ingestion as a Dagster pipeline (partitioned, pure processing, idempotent) | Working | `pipelines/kb_ingest/` (documents/processing/resources/assets/definitions), `tests/test_kb_processing.py` (pure stage, offline); live-validated: `dagster asset materialize` ran source_pdf -> document_chunks -> pgvector_index end-to-end, per-document refresh (AD18) |
| Advisory layer (feature-gated, non-binding, self-revised) | Working | `application/advisory.py`, `infrastructure/litellm_advisor.py`, `tests/test_advisory.py` (parked-off, containment, Reflexion revise) |
| Graded autonomy v2 (model routes, code keeps veto) | Working | `application/agent.py` (`AgentDecider`), `domain/rules.py` (`route`), `evals/autonomy.yaml` + `tests/test_eval.py::test_autonomy_routing_gate`, `tests/test_autonomy.py` |
| Fully-autonomous agent v3 (model chooses skills AND verdict) | Working | `application/autonomous.py`, `infrastructure/litellm_agent.py`, `tests/test_autonomous.py` (floor, shadow divergence, bounded loop); kill-switch in `app.py::decide_autonomous`; live-validated against the gateway (see MISSION-004) |
| Live open-data ports (Recherche d'entreprises / BODACC / GLEIF) | Partial | `infrastructure/registry_http.py`, `bodacc_http.py`, `gleif_http.py`; `tests/test_live.py` exists but is `-m online` (opt-in, no CI); exercised live by the owner |
| Langfuse spans (one project; each call once) | Working | `infrastructure/langfuse_trace.py` (`NoopTrace` default, spans only), `settings.py`; live-validated (the Reflexion runs this session emitted spans to the dedicated #5 project) |
| Langfuse model-quality dataset run (concern eval) | Working | `evals/concern.py` (`run_experiment`), `tests/test_concern.py` (scoring math offline); live-validated: the `concern-baseline` experiment ran on the dedicated #5 Langfuse project over a clean 6-item human-labelled dataset (orphan items purged) |
| RAG retrieval-quality eval (Recall@K over the KB) | Working | `evals/retrieval.yaml` + `evals/retrieval.py`, `evals/scorers.py::retrieval_hit_at_k`, `tests/test_retrieval.py`; live-validated: **Recall@3 = 1.00** over 7 targeted queries (each routes to the right guideline) |
| Prompt-registry Langfuse mirror (idempotent upsert) | Partial | `scripts/sync_prompts.py`, `prompts.py::langfuse_payloads`, `tests/test_prompts.py` (payload shape); the upsert itself needs a live Langfuse |
| Financial factor from filed accounts (INPI/RNE, additive, grounded) | Working | `domain/models.py` (`Financials`, `FactorKey.financial_health`), `domain/rules.py` (negative equity -> hard flag; `REQUIRED` excludes it), `application/engine.py` (`_financial_factor`), `infrastructure/fixtures.py` (`FixtureFinancials`), `tests/test_financials.py`, eval scenarios OMEGA/SIGMA; verdict change validated (AD19) |
| Live financials signal (Recherche d'entreprises, net loss -> concern) | Working | `infrastructure/financials_recherche.py` (`RechercheEntreprisesFinancials`), wired in `app.py` live mode, `tests/test_financials.py`; live-validated (OVH FY2025 real CA + resultat net). No key, no block. Net loss = concern (not the equity hard flag) |
| Live INPI financials adapter (comptes annuels, real equity) | Blocked | `infrastructure/financials_http.py` (`HttpFinancials`) + `scripts/inpi_login.py` (SSO -> token). Login works (browser UA); the RNE data endpoint returns 403 `Vous n'avez pas les droits` - the account needs INPI-granted API data rights. Ready once granted |
| Sanctions/PEP live screening (reuse #1 yente) | Not started | `infrastructure/screening.py` is `StubScreening` (cannot clear -> ABSTAIN); `#1` exposes no running `screen_entity`; the `ScreeningPort` seam is ready (AD10) |
| Streamlit UI + HumanDecision capture | Partial | `streamlit_app.py` present and runs (captured in the blog proof); `HumanDecision` model exists in `domain/models.py` but the record path is not exercised by a test |

## Next to practice
- Wire the live sanctions `ScreeningPort` onto #1 `screen_entity` (yente + OpenSanctions) so a live
  `GO` can actually clear, and keep the stub-abstains-on-no-screen behaviour as the fail-safe.
- Run `evals/concern.py` against the dedicated #5 Langfuse project; record an agreement rate and
  inspect a real trace per item; confirm the generation carries the prompt identity metadata.
- Re-run the autonomous smoke across several runs and record how often GAMMA diverges (temperature 0
  is not determinism); use it to argue, in numbers, why the model is never determinative.
