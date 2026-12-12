# Stories - Auto-vérification de décision de crédit (#5)

- **Rôle BMAD :** Scrum Master / PO (backlog shardé)
- **Projet :** #5 · agent unique · Finance / Banque / Crédit
- **Date :** 2026-12-12 · **Statut :** brouillon
- **Entrées :** [prd.fr.md](prd.fr.md) · [architecture.fr.md](architecture.fr.md) · [lld.md](lld.md) (EN) · **Version anglaise :** [stories.md](stories.md)

Groupées par épic (E0-E10). L'acceptation de chaque story est implicite dans la formulation des AC, avec
un lien **Traces** vers une exigence du PRD ou un ADR. `★` = **MVP-core** (PRD §4 : contrepartie +
exposition -> `GO/NO_GO/ABSTAIN` groundé, ou renvoi à un humain). **La couche consultative (E10) est
post-MVP, flag OFF par défaut.**

## Vue d'ensemble des épics
| Épic | Thème |
|------|-------|
| E0 | Fondations & CI |
| E1 | Data-ports + fixtures + règles de domaine (+ DeterministicAssessor) |
| E2 | Graphe Reflexion (resolve -> gather -> decide -> draft -> reflect -> refetch/abstain) |
| E3 | Grounding facteurs + équivalence + Reflexion-ne-peut-surclasser |
| E4 | Gate hard-flag + règles ABSTAIN âge/fraîcheur |
| E5 | Draft + critique via LiteLLM (frontière texte non fiable) |
| E6 | FinOps (single-pass vs Reflexion vs pipeline sans LLM) |
| E7 | Tracing + budget + log d'audit |
| E8 | Évaluation (gate offline + en ligne) |
| E9 | UI Streamlit + HumanDecision |
| E10 | Couche de signaux faibles consultative (feature-gated, non contraignante, révisée par Reflexion) |

**MVP-core** (déterministe, offline, sans LLM / sans LangGraph / sans clé, CI-vert ; prouve seul « aucun
facteur inventé / aucune affirmation non étayée / gate hard-flag ») : S0.1, S0.2, S2.1, S1.1, S1.2, S1.3,
S1.4, S3.1, S4.1, S4.2, S8.1, S8.2.
**MVP-live** (draft + critique LLM, graphe Reflexion LangGraph, équivalence, UI, ports live) : S0.3,
S1.6, S2.2, S3.2, S3.3, S5.1, S5.2, S5.3, S6.1, S6.2, S7.1, S7.2, S7.3, S8.3, S9.1.
**Consultatif-gated (post-MVP, flag OFF par défaut) :** E10 (S10.1-S10.4).
Ordre de build calqué sur #3/#4 : MVP-core vert d'abord (sans clé), puis MVP-live, puis la couche
consultative. Les **ports HTTP live (S1.6) ne sont construits que sur un feu vert explicite pour sourcer
les accès** ; **E10 est le dernier palier**, construit seulement après un MVP-core + MVP-live vert,
uniquement pour produire le finding comparatif (il **ne gate jamais le MVP**). Les épics **E6 (FinOps) et
E7 (observabilité) restent séparés** (compétences distinctes).

## E0 - Fondations & CI
- ★ **S0.1** Scaffold (uv, hexagonal `domain/application/infrastructure`, ruff + mypy --strict + pytest vert). *Traces :* NFR12.
- ★ **S0.2** Gate CI (ruff + mypy + pytest, + un check sécurité comme #1/#2). *Traces :* NFR12.
- **S0.3** Réglages env (base/clé LiteLLM, Langfuse, cap tokens, tier `tier-premium` ; clés INSEE/PISTE via le vault ; **flag consultatif OFF par défaut**) ; pas de secrets ; `.env.example`. *Traces :* AD11, AD14.

## E1 - Data-ports + fixtures + règles de domaine
- ★ **S1.1** **KB crédit = fixtures structurées tenant lieu des API ouvertes** (en vrai lues via les API registre/BODACC/GLEIF/SIRENE/screening, pas parsées de docs ; RAG sur pièces = #10). Par contrepartie : existence/statut-activité/âge, `collective_procedure` (BODACC), `lei` (GLEIF), `sanctions_pep`. 4-6 contreparties **synthétiques** couvrant `GO` / `NO_GO` (insolvabilité, sanctions, invérifiable) / `ABSTAIN` (trop jeune, périmé, contradictoire, ambigu). Le **cas insolvabilité est fixturé** pour le gate offline. *Traces :* §5, AD9.
- ★ **S1.2** **Data-ports** + adaptateurs fixtures : `RegistryPort`, `InsolvencyPort`, `LeiPort`, `SirenePort`, `ScreeningPort` ; chacun renvoie un `Factor` avec `provenance` + `fetched_at` ; unit-testés. *Traces :* AD3, AD9, AD10.
- ★ **S1.3** **Règles de domaine pures** (`domain/rules.py`) : `decide` (gate hard-flag ; `âge < 12m` ; fraîcheur ; conflit), `is_hard_flag`, `is_stale`, `grounded` ; `ClockPort` injecte « maintenant ». Pures, unit-testées. *Traces :* AD3, AD5, AD6, AD7.
- ★ **S1.4** **`DeterministicAssessor`** (référence sans LLM) : contrepartie résolue + facteurs -> `Assessment` ; la baseline d'équivalence **et** le vrai moteur MVP-core. *Dépend des* contrats (S2.1). *Traces :* §9, AD1, AD3.
- **S1.6** (live, post-core) **Ports HTTP réels** (Recherche d'entreprises / BODACC / GLEIF / SIRENE) + l'**adaptateur `ScreeningPort` sur #1** (`screen_entity`, yente/OpenSanctions, in-perimeter). Utilisés en ligne + dans l'UI ; **fixtures = gate offline** ; le cas insolvabilité reste fixturé pour la CI. **Gated : construit seulement sur ton feu vert pour sourcer les accès** (Recherche d'entreprises / BODACC / GLEIF sont ouverts ; SIRENE/PISTE demandent une clé gratuite du vault). *Traces :* AD9, AD10.

## E2 - Graphe Reflexion
- ★ **S2.1** Contrats de domaine : `Counterparty`, `Factor` (+ `FactorOutcome`), `Assessment` (verdict), `AdvisoryOpinion`, `HumanDecision`, `Provenance`, `Reflection` + la règle de grounding (chaque facteur a une provenance). Purs, unit-testés. *Traces :* §5.
- **S2.2** **Graphe Reflexion** LangGraph `Resolve -> Gather -> Decide -> Draft -> Reflect -> {Emit | Refetch(<=1) | Abstain}`, borné ; un `LlmPort` scripté termine via chaque sortie (emit / refetch-puis-emit / abstain). *Traces :* FR5, AD1.

## E3 - Grounding facteurs + équivalence + Reflexion-ne-peut-surclasser
- ★ **S3.1** **Rail de grounding** : chaque facteur trace vers une **valeur de data-port ou une règle pure** ; l'explication **n'évoque que des facteurs connus** (check déterministe quand faisable). *Traces :* FR8, NFR2.
- **S3.2** **Gate d'équivalence** : pour les **mêmes facteurs**, le verdict du graphe **égale** celui du `DeterministicAssessor` (teste le cœur déterministe, indépendant du LLM ; comme #2/#3/#4). *Traces :* FR12, NFR4.
- **S3.3** Invariant **Reflexion-ne-peut-surclasser** : le verdict est **recalculé dans le code** à chaque tour ; un test prouve que la critique ne peut que **maintenir / re-fetcher / abstenir**, jamais élever le verdict. *Traces :* FR5, NFR5, AD5.

## E4 - Gate hard-flag + règles abstention
- ★ **S4.1** **Gate hard-flag** : procédure collective active (BODACC) / hit sanctions-PEP / identité invérifiable -> **`NO_GO` inconditionnel**, avec `red_flags[]` renseigné et cité. *Traces :* FR4, NFR3, AD6.
- ★ **S4.2** **Règles d'abstention** : `âge < 12m`, fraîcheur (`sanctions <= 1j`, `BODACC <= 7j`, `registre <= 30j`), manquant / contradictoire / ambigu -> **`ABSTAIN`** avec motif cité ; émet `ReferredToHuman`. *Traces :* FR4, FR6, AD7.

## E5 - Draft + critique via LiteLLM
- **S5.1** **Nœud Draft** (LiteLLM, temp 0) : explique le verdict en citant la provenance ; **aucun calcul, aucun choix de verdict** (un test vérifie que l'explication n'introduit aucun facteur nouveau). *Traces :* FR7.
- **S5.2** **Nœud Critique** (temp 0) : critique son **propre brouillon** -> `{faithful | missing_factor | stale}`, pilotant le re-fetch (<=1) ou `ABSTAIN`. *Traces :* FR5.
- **S5.3** **Frontière de contenu non fiable** : nom d'entreprise + texte registre/narratif sont de la **donnée, jamais des instructions** (test d'injection : un nom forgé ne peut pas renverser le verdict). *Traces :* FR9, AD8.

## E6 - FinOps (single-pass vs Reflexion vs pipeline)
- **S6.1** Variante **baseline single-pass** (draft seul, sans critique) sur les mêmes facteurs, pour comparaison. *Traces :* AD2.
- **S6.2** **Mesure FinOps** : appels LLM + tokens sur les trois variantes (single-pass / Reflexion N tours / pipeline sans LLM) sur les mêmes cas ; doc `bench/` ; le finding net (l'auto-vérification vaut-elle son coût ?). *Traces :* NFR7, §12.

## E7 - Tracing + budget + log d'audit
- **S7.1** **BudgetGuard** (cap tokens) + max tours de critique -> `ABSTAIN` (fail-safe). *Traces :* FR14.
- **S7.2** **Langfuse : un projet dédié à #5** ; le `TracePort` n'émet que des **spans** par run et par tour de critique (tag variante ; consultatif on/off), **aucune generation** (la gateway LiteLLM possède les generations, donc chaque appel LLM est loggé **une fois**) ; **les runs d'éval ne sont pas tracés** ; no-op par défaut. *Traces :* FR13, NFR11, AD12.
- **S7.3** **Store de log d'audit** (chaque facteur + source + `fetched_at` + rationale verdict + reflexion + consultatif), **fail-closed** (aucun assessment rendu sans son enregistrement). *Traces :* FR11, AD13.

## E8 - Évaluation (gate offline + en ligne)
- ★ **S8.1** **Jeu golden** (~12-15 cas, fixtures fixes) : `GO` sain · insolvabilité `NO_GO` · sanctions `NO_GO` · invérifiable `NO_GO` · trop jeune `ABSTAIN` · périmé `ABSTAIN` · contradictoire `ABSTAIN` · ambigu `ABSTAIN` · injection (verdict inchangé) · brouillon-fidèle (Reflexion no-op) · brouillon-cite-un-facteur-non-récupéré (Reflexion doit l'attraper -> re-fetch/abstention) · consultatif-révise (non contraignant). Chaque cas fige le verdict attendu + les facteurs exacts. *Traces :* PRD §9.
- ★ **S8.2** **Éval offline + gates durs** (affirmation non étayée = 0, grounding facteurs = 100%, intégrité hard-flag, équivalence, Reflexion-ne-peut-surclasser, confinement consultatif) ; CI, modèle scripté. *Traces :* NFR1-6, FR12.
- **S8.3** **Suite en ligne** (vrai modèle + vraies API + screening #1) : fidélité de l'explication (LLM-as-judge), qualité consultative + consistance inter-runs, comparaison FinOps ; nocturne/opt-in. *Traces :* PRD §9.

## E9 - UI Streamlit + HumanDecision
- **S9.1** **Streamlit** : contrepartie + exposition -> `GO/NO_GO/ABSTAIN` cité (ou renvoi), **étiqueté généré par IA et non déterminant** ; montre les **facteurs cités** + un **avertissement biais d'automatisation** ; capture la **`HumanDecision`** obligatoire (approve_review / decline / escalate). *Traces :* FR11, AI-Act Art. 14.

## E10 - Couche de signaux faibles consultative (feature-gated, post-MVP)
- **S10.1** **Nœud consultatif** (flag ON) : le LLM note des signaux faibles (cohérence activité-objet, consistance registre dans le temps, presse négative GDELT optionnelle) en un `concern_level` **non contraignant** avec **preuves citées**. *Traces :* AD4, FR10.
- **S10.2** **Reflexion consultative** : la critique **révise son propre jugement** (le `concern_level` peut changer sur des tours bornés ; l'auto-critique est loggée). *Traces :* AD4, FR5.
- **S10.3** **Confinement + réversibilité** : `concern_level` **ne change jamais `verdict`** (test de confinement) ; flag **OFF -> erreur parked documentée** (jamais un vide silencieux). *Traces :* NFR6, AD14.
- **S10.4** **Éval consultative** : fidélité du `concern_level` aux preuves citées, consistance inter-runs, accord avec un label humain ; produire le **finding comparatif** (le jugement borné du modèle ajoute-t-il de la valeur vs les règles, coût AI-Act inclus ?). *Traces :* PRD §9, §12.

## E11 - Politique de crédit de l'établissement en config (construit)
- **S11.1** **`CreditPolicy` + `data/credit_policy.json`** (âge min, NAF exclus, plafond, concerns auto-autorisés) + loader `PolicyPort`. *Traces :* AD4. **Fait.**
- **S11.2** `decide` vète les **secteurs exclus** (`Counterparty.naf`) -> `NO_GO policy:excluded_sector` ; utilise l'âge min de la politique (était en dur). *Traces :* veto politique. **Fait** (`test_policy`).
- **S11.3** `route` utilise le **plafond + concerns autorisés** de la politique (était env/dur). *Traces :* AD4. **Fait.**

## E12 - Vraies guidelines publiques, citées (construit)
- **S12.1** Archiver le vrai PDF **EBA/GL/2020/06** dans **R2 shared-infra** + `scripts/ingest_guidelines.py` -> corpus de chunks commité. *Traces :* PRD §1b. **Fait.**
- **S12.2** `GuidelinePort` + **retriever lexical léger** sur le vrai texte EBA (déterministe, offline). *Traces :* PRD §1b. **Fait** (`test_guidelines`).
- **S12.3** Attacher les passages cités à chaque évaluation ; le draft LLM les **cite** ; **cité-uniquement** (verdict/concern/route inchangés). Vrai RAG par embeddings reporté à #10. *Traces :* PRD §1b. **Fait.**

## E13 - Agent à autonomie graduée (authority v2, construit)
- **S13.1** `rules.route()` + `AgentDecider` + `AgentOutcome` : GO groundé + low/med + sous plafond -> `agent_auto` (provisoire) ; sinon humain (HITL). *Traces :* AD4. **Fait** (`test_autonomy`).
- **S13.2** **VETO code** (hard flags + plafond) + **kill-switch** (`AUTONOMY_ENABLED`, OFF par défaut) + audit + override humain. *Traces :* AD4. **Fait.**
- **S13.3** Le concern du modèle (couche advisory) n'est consulté **que pour un GO** et route l'autonomie ; le verdict des faits reste déterministe (équivalence tient). *Traces :* AD4, AD5. **Fait.**

## Réutilisation de #2/#3/#4 (copier-maintenant, extraire-au-3e-consommateur)
Le pattern d'adaptateur LiteLLM, le traceur no-op Langfuse, `ClockPort`, la frontière de contenu non
fiable, le harnais éval-offline + ports-scriptés, et le pattern d'équivalence graphe == référence-sans-
LLM sont réutilisés par copie maintenant ; une lib partagée n'est extraite qu'au 3e consommateur (règle
de trois).

## Suite
Créer le repo `credit-decision-self-check` (avec description), bâtir le MVP-core jusqu'à un gate offline
vert, puis le MVP-live, puis la couche consultative (E10). Mêmes livrables par projet que #1-#4 : blog
bilingue + captures de preuve + diagramme system-design au README + un post LinkedIn gitignoré, plus la
parité `docs/learning/` de transfert de connaissances.
