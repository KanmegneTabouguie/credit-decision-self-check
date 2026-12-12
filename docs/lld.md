# Low-Level Design (LLD): Credit-decision self-check (#5)

- **BMAD role:** Architect (LLD, the drill-down from the HLD to code). **QA verifies the code matches
  this LLD.**
- **Inputs:** [architecture.md](architecture.md) (HLD) · [prd.md](prd.md)
- UML is expressed in **mermaid** (class/sequence/state), which renders on GitHub and is UML-equivalent.
- Language: Python 3.12, pydantic v2, hexagonal; `mypy --strict`. Package `credit_decision_self_check`.

## 1. Scope
This LLD specifies the classes, interfaces, the sequence of the Reflexion run, the state machine, the
design-pattern mapping and the error handling for the MVP (decision layer) and the feature-gated
advisory layer. It is the contract QA checks the implementation against; it does not restate the HLD
rationale (see the ADRs).

## 2. Class model

```mermaid
classDiagram
  direction LR

  class Counterparty {
    +siren: str
    +name: str
    +legal_form: str
    +age_days: int
    +status: str
    +lei: str | None
    +provenance: list~Provenance~
  }
  class Factor {
    +key: FactorKey
    +value: str
    +outcome: FactorOutcome
    +provenance: Provenance
    +fetched_at: datetime
  }
  class Assessment {
    +assessment_id: str
    +verdict: Verdict
    +counterparty: Counterparty
    +factors: list~Factor~
    +red_flags: list~FactorKey~
    +explanation: str
    +reason: str | None
    +reflection: Reflection
  }
  class AdvisoryOpinion {
    +enabled: bool
    +concern_level: ConcernLevel
    +signals: list~Signal~
    +reflection: Reflection
    +disclaimer: str
  }
  class HumanDecision {
    +assessment_id: str
    +decision: Decision
    +analyst: str
    +decided_at: datetime
    +note: str | None
  }
  class Provenance {
    +source: str
    +ref: str
    +fetched_at: datetime
  }
  class Reflection {
    +rounds: int
    +revised: bool
    +notes: list~str~
  }

  class Verdict {
    <<enumeration>>
    GO
    NO_GO
    ABSTAIN
  }
  class FactorKey {
    <<enumeration>>
    existence
    activity_status
    age
    collective_procedure
    sanctions_pep
    identity
  }
  class FactorOutcome {
    <<enumeration>>
    neutral
    concern
    blocking
  }

  Assessment "1" o-- "*" Factor
  Assessment "1" --> "1" Counterparty
  Assessment "1" --> "1" Reflection
  Factor "1" --> "1" Provenance
  AdvisoryOpinion "1" --> "1" Reflection

  class AssessCredit {
    +registry: RegistryPort
    +insolvency: InsolvencyPort
    +lei: LeiPort
    +screening: ScreeningPort
    +llm: LlmPort
    +clock: ClockPort
    +trace: TracePort
    +audit: AuditPort
    +advisory_enabled: bool
    +assess(req: AssessmentRequest) Assessment
  }
  class DeterministicAssessor {
    +assess(req, factors) Assessment
  }
  class DecisionRules {
    <<module (pure)>>
    +decide(factors, now) Verdict
    +is_hard_flag(factor) bool
    +is_stale(factor, now) bool
    +grounded(assessment) bool
  }

  class RegistryPort { <<interface>> +resolve(q) Counterparty +status(siren) Factor }
  class InsolvencyPort { <<interface>> +collective_procedure(siren) Factor }
  class LeiPort { <<interface>> +lei(siren) Factor }
  class ScreeningPort { <<interface>> +screen_entity(name, extra) Factor }
  class LlmPort { <<interface>> +draft(assessment) str +critique(assessment, draft) Critique +advise(ctx) AdvisoryDraft }
  class ClockPort { <<interface>> +now() datetime }
  class TracePort { <<interface>> +span(name) Span }
  class AuditPort { <<interface>> +record(run) None }

  AssessCredit ..> DecisionRules
  AssessCredit ..> DeterministicAssessor : equivalence check
  AssessCredit ..> RegistryPort
  AssessCredit ..> InsolvencyPort
  AssessCredit ..> LeiPort
  AssessCredit ..> ScreeningPort
  AssessCredit ..> LlmPort
  AssessCredit ..> ClockPort
  AssessCredit ..> TracePort
  AssessCredit ..> AuditPort
```

## 3. Sequence: a Reflexion assessment (with re-fetch and advisory)

```mermaid
sequenceDiagram
  autonumber
  actor Analyst
  participant UC as AssessCredit
  participant REG as RegistryPort
  participant SRC as InsolvencyPort/LeiPort/ScreeningPort
  participant RULES as DecisionRules (pure)
  participant LLM as LlmPort
  participant AUD as AuditPort

  Analyst->>UC: assess(siren/name, exposure)
  UC->>REG: resolve(q)
  alt unresolved / ambiguous
    REG-->>UC: none / many
    UC->>RULES: decide([]) => ABSTAIN
    UC-->>Analyst: Assessment(ABSTAIN, reason) [ReferredToHuman]
  else resolved
    REG-->>UC: Counterparty
    UC->>SRC: gather factors (status, BODACC, GLEIF, screen_entity)
    SRC-->>UC: Factor[] (+ provenance + fetched_at)
    UC->>RULES: decide(factors, now)
    RULES-->>UC: Verdict (hard-flag gate; age/stale => ABSTAIN)
    UC->>LLM: draft(assessment)
    LLM-->>UC: explanation
    loop bounded: rounds < N and budget left (MVP: N critique rounds, at most 1 re-fetch)
      UC->>LLM: critique(assessment, draft)
      LLM-->>UC: Critique{gap?, missing_factor?, stale?}
      alt no gap
        UC->>UC: break (faithful)
      else missing source / ignored signal
        UC->>SRC: re-fetch the specific factor
        SRC-->>UC: Factor (updated)
        UC->>RULES: decide(factors, now)  // recomputed in code; may only drop to ABSTAIN
        UC->>LLM: draft(assessment)
      else unresolvable / rounds exhausted
        UC->>UC: force ABSTAIN
      end
    end
    opt advisory_enabled
      UC->>LLM: advise(soft-signal ctx)
      LLM-->>UC: AdvisoryDraft (concern + cited evidence)
      UC->>LLM: critique(advisory)  // Reflexion revises the judgement
      LLM-->>UC: revised concern (non-binding)
    end
    UC->>AUD: record(factors, sources, rationale, reflection, advisory)
    UC-->>Analyst: Assessment (+ AdvisoryOpinion?) ; awaits HumanDecision
  end
```

**Invariant shown in the loop:** after any re-fetch the verdict is **recomputed by `DecisionRules`
(pure code)** from the current factors. The LLM critique never writes the verdict; it can only cause a
re-fetch (which may move the verdict **down** to `ABSTAIN`, e.g. a now-stale or missing factor) or force
`ABSTAIN`. Upgrades are structurally impossible.

**MVP bound:** at most **1 re-fetch round**; a second unresolved gap (or exhausted token budget) ->
`ABSTAIN` (fail-safe). This keeps the loop simple and terminating while still exercising the re-fetch
path. The audit write is **fail-closed**: an assessment is never returned without its `AuditRecord`.

## 4. State machine (verdict + reflexion)

```mermaid
stateDiagram-v2
  [*] --> Resolving
  Resolving --> Abstained: unresolved/ambiguous
  Resolving --> Gathering: resolved
  Gathering --> Deciding: factors + provenance
  Deciding --> Drafting: GO | NO_GO | ABSTAIN (code)
  Drafting --> Reflecting
  Reflecting --> Emitting: faithful (no gap)
  Reflecting --> Gathering: re-fetch (bounded)
  Reflecting --> Abstained: unresolvable / budget exhausted
  Emitting --> Advising: advisory ON
  Emitting --> AwaitingHuman: advisory OFF (parked)
  Advising --> AwaitingHuman
  Abstained --> AwaitingHuman: ReferredToHuman
  AwaitingHuman --> [*]: HumanDecision
```

## 5. Interface specifications (ports)
Signatures (pydantic models elided). All ports are `Protocol`s; adapters live in `infrastructure/`.

```
RegistryPort.resolve(query: str) -> Counterparty | None        # None -> ABSTAIN (unresolved)
RegistryPort.status(siren: str) -> Factor                      # existence + activity_status + age
InsolvencyPort.collective_procedure(siren: str) -> Factor      # BODACC; outcome=blocking if active
LeiPort.lei(siren: str) -> Factor                              # GLEIF; identity strength
ScreeningPort.screen_entity(name: str, extra: dict) -> Factor  # #1 yente; outcome=blocking on hit
LlmPort.draft(assessment: Assessment) -> str                   # explanation only; no verdict, no math
LlmPort.critique(assessment, draft: str) -> Critique           # {faithful: bool, missing: FactorKey|None, stale: bool, note}
LlmPort.advise(ctx: AdvisoryContext) -> AdvisoryDraft          # non-binding; feature-gated
ClockPort.now() -> datetime
TracePort.span(name: str) -> ContextManager
AuditPort.record(run: AuditRecord) -> None
```

**Decision rules (pure, `domain/rules.py`):**
```
decide(factors: list[Factor], now: datetime) -> Verdict
  if any factor.outcome == blocking                -> NO_GO          # hard-flag gate (AD6)
  if unresolved or any required factor missing      -> ABSTAIN
  if is_stale(f, now) for any required f            -> ABSTAIN        # sanctions<=1d, BODACC<=7d, registry<=30d (AD7)
  if counterparty.age_days < 365                    -> ABSTAIN        # age < 12m (AD7)
  if conflicting factors                            -> ABSTAIN
  else                                              -> GO             # eligible for human review
grounded(a: Assessment) -> bool   # every factor traces to a Provenance; every explanation claim maps to a factor
```

## 6. Design-pattern mapping
| Pattern | Where | Why |
|---------|-------|-----|
| **Ports & Adapters (hexagonal)** | all ports in `application/`, adapters in `infrastructure/` | swap fixtures <-> live APIs; test the core with no network |
| **Strategy** | `LlmPort` (fixture scripted vs LiteLLM), data-ports (fixture vs HTTP) | deterministic offline gate vs live |
| **Specification / rules object** | `DecisionRules.decide` as composable pure predicates (hard-flag, stale, age, conflict) | each rule unit-testable; the verdict is a transparent composition, not a black box |
| **Template Method (bounded loop)** | the Reflexion loop skeleton (draft -> critique -> refetch/abstain) with the critique step pluggable | the control flow is fixed and safe; only the critique content varies |
| **Null Object** | `NoopTrace`; advisory **OFF** returns a typed parked error object, not null | safe defaults; advisory-off is explicit, never a silent empty (AD14) |
| **Reference implementation / equivalence** | `DeterministicAssessor` mirrors `decide` with no LLM | the equivalence gate proves the model does not own the verdict (AD3/AD5) |
| **Facade** | `AssessCredit` use-case over the ports | one entry point for the graph node and the UI |

## 7. Error handling (fail-safe to ABSTAIN)
| Failure | Handling |
|---------|----------|
| `RegistryPort.resolve` returns None / many | `ABSTAIN` (unresolved/ambiguous), `reason` set, `ReferredToHuman` |
| A data-port raises / times out | caught; the missing factor is marked absent; `decide` -> `ABSTAIN` (never guess) |
| A factor is stale (freshness rule) | `ABSTAIN` with the stale factor named |
| `LlmPort.draft/critique` raises or returns malformed | retry once; then stop the loop and emit the **code verdict** with a minimal templated explanation (the verdict never depends on the LLM) |
| Reflexion rounds / token budget exhausted | stop and `ABSTAIN` (fail-safe, FR14) |
| Advisory flag OFF but advisory requested | typed **parked error** (documented), never a silent/empty advisory (AD14) |
| `AuditPort.record` fails | the run fails closed (no assessment returned without an audit record), because traceability is a regulatory control (AD13) |

## 8. Module layout
```
src/credit_decision_self_check/
  domain/        models.py · rules.py (decide, is_hard_flag, is_stale, grounded) · provenance.py
  application/   ports.py · assess.py (AssessCredit) · deterministic.py (DeterministicAssessor)
  infrastructure/ graph.py (LangGraph Reflexion) · litellm_llm.py · fixtures.py ·
                  registry_http.py · bodacc_http.py · gleif_http.py · sirene_http.py ·
                  screening.py (#1) · langfuse_trace.py · audit.py · settings.py
  app.py         composition root (fixtures vs live by env; advisory flag) · streamlit_app.py
```

## 9. Traceability to the HLD / ADRs
`decide` + `DeterministicAssessor` = AD3/AD5/AD6/AD7 · the bounded loop = AD1/AD2 · `advise` +
parked-error Null Object = AD4/AD14 · `ScreeningPort` = AD10 · HTTP adapters + fixtures = AD9 ·
untrusted-text handling in `draft/critique` prompts = AD8 · `AuditPort` fail-closed = AD13 · Langfuse
spans per round = AD12.

## 10. Update: authority v2, policy and guidelines (supersedes v1 where they differ)

### New domain + application components
- `CreditPolicy` (domain): `min_age_months`, `excluded_naf_prefixes`, `exposure_ceiling_eur`,
  `auto_allowed_concerns`. Loaded from `data/credit_policy.json` via `infrastructure/policy.py`.
- `Counterparty.naf` added (sector), captured by the registry adapter for the policy exclusion check.
- `rules.decide(cp, factors, now, policy=DEFAULT_POLICY)`: adds the **policy veto** (excluded NAF ->
  `NO_GO policy:excluded_sector`) and uses `policy.min_age_months` (was a constant).
- `rules.route(verdict, concern, exposure, exposure_ceiling, autonomy_enabled, allowed_concerns)
  -> RouteResult{route, reason}`: the **graded-autonomy** rule. Order = code veto (autonomy off /
  verdict != GO / over-ceiling), then the model's judgement (concern in allowed -> `agent_auto`, else
  human). Pure; unit-tested in `test_autonomy`.
- `AgentOutcome` (domain): `{assessment, concern_level, route: agent_auto|human_approval, provisional,
  reason, exposure, exposure_ceiling}`.
- `AgentDecider` (application): `assess` (code verdict) -> consult the advisory **concern only for a
  GO** -> `route` -> `AgentOutcome` + audit. Holds the `CreditPolicy` (ceiling + allowed concerns).
- `GuidelinePort` + `LangChainPgVectorGuidelines` (infra): semantic top-k over a real pgvector store
  (LangChain `PGVector`, embeddings via the LiteLLM gateway), behind the port so the core never imports
  LangChain (AD17); `engine.retrieve_guidelines` attaches them to the assessment; the LLM draft cites
  them. Cited only. Offline/CI has no `DATABASE_URL`, so guidelines are disabled (nothing cited).
- `AdvisorPort` + `AdvisoryLayer` + `LiteLLMAdvisor`: the non-binding soft-signal judgement (OFF by
  default; `AdvisoryParkedError` when queried disabled). Its `concern_level` is what `AgentDecider`
  consults to route autonomy.

### Sequence (authority v2)
`AgentDecider.decide(req)` -> `assessor.assess` (deterministic verdict, cited guidelines attached) ->
if `GO` and autonomy on: `advisory.assess -> concern` (LlmError -> concern None -> human) ->
`route(verdict, concern, exposure, policy.ceiling, enabled, policy.allowed)` -> `AgentOutcome` -> audit.

### Pattern additions
Specification/config object (`CreditPolicy` as externalised rules) · Strategy (`GuidelinePort`:
file-corpus now, pgvector in #10) · the route rule as a pure decision table (code veto first, model
judgement second) · kill-switch + feature-gate (reversibility) for autonomy and the advisory layer.

### Module layout additions
`application/`: `agent.py` (`AgentDecider`), `advisory.py` (`AdvisoryLayer`), `engine.py`
(`retrieve_guidelines`). `infrastructure/`: `policy.py`, `langchain_guidelines.py` (pgvector RAG),
`litellm_advisor.py`,
`registry_http.py`/`bodacc_http.py`/`gleif_http.py`/`screening.py`/`httpclient.py` (live ports).
`data/`: `credit_policy.json` (EBA corpus lives in pgvector, ingested by the Dagster pipeline
`pipelines/kb_ingest/`).

### Traceability (v2)
`CreditPolicy`/`decide`/`route` veto + `AgentDecider`/`AgentOutcome` = **AD4** (authority v2) ·
guidelines retrieval cited-only = PRD §1b · kill-switch/feature-gate = AD14 · facts verdict ==
no-LLM pipeline still holds (AD3/AD5, equivalence).
