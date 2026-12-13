# Architecture : Auto-vérification de décision de crédit (#5)

- **Rôle BMAD :** Architect (HLD + décisions clés). Conception bas niveau dans [lld.md](lld.md) (EN).
- **Projet :** #5 · agent unique · Finance / Banque / Crédit · s'appuie sur #2 (grounding, texte non
  fiable), #3 (abstention, équivalence) et #4 (rails déterministes, discipline agent)
- **Date :** 2026-12-12 · **Statut :** brouillon (pour revue)
- **Entrées :** [prd.fr.md](prd.fr.md) · [project-brief.md](project-brief.md) · **Version anglaise :** [architecture.md](architecture.md)

## 1. Contexte

```mermaid
flowchart LR
  U["Analyste crédit<br/>UI Streamlit"] -->|"contrepartie (SIREN/nom) + exposition"| A(("Auto-verif credit<br/>Reflexion, LangGraph"))
  A -->|"resolution / facteurs (data ports)"| R["Recherche d'entreprises<br/>SIRENE · GLEIF · BODACC"]
  A -->|"screen_entity (sanctions/PEP)"| Y["#1 MCP / yente<br/>OpenSanctions, in-perimeter"]
  A -->|"brouillon + auto-critique (+ jugement consultatif)"| L["Gateway LiteLLM<br/>tiers Claude, EU"]
  A -->|"spans, tokens, tours de critique"| T["Langfuse"]
  A -->|"facteur + source + rationale"| D["Log d'audit<br/>(tracabilite, AI-Act Art.12)"]
  A -->|"GO / NO-GO / ABSTAIN (cite) OU renvoi"| U
  U -->|"HumanDecision (approve_review / decline / escalate)"| A
  A -.->|"couche consultative (feature-gated, non contraignante)"| X[("GDELT presse negative<br/>optionnel, en ligne")]
```
Le chemin du verdict (registre + BODACC + GLEIF + sanctions) est **cœur** ; la couche de signaux
faibles consultative (et GDELT) est **feature-gated et non contraignante**.

## 2. Moteurs architecturaux (issus du PRD)

| Moteur | Conséquence |
|--------|-------------|
| Aucun verdict de crédit non étayé / halluciné (sûreté, régulé) | **les facteurs sont des valeurs de data-port ou des règles de domaine pures**, jamais le LLM ; le **verdict est du code** ; il **égale un pipeline sans LLM** |
| Les hard red flags ne doivent jamais être contournés | procédure collective active / hit sanctions-PEP / identité invérifiable **forcent `NO_GO` dans le code**, indépendamment du modèle |
| Reflexion doit améliorer l'honnêteté, pas inventer de l'autorité | l'auto-critique porte sur l'**explication** ; un manque déclenche **re-fetch ou `ABSTAIN`** ; le verdict est **recalculé dans le code** à chaque tour, donc la critique **ne peut jamais surclasser** |
| Un jugement borné du modèle est permis, mais seulement comme avis | la **couche de signaux faibles** est **feature-gated, non contraignante, réversible** (flag off -> erreur parked documentée) ; elle ne change jamais le verdict |
| Cas d'usage haut risque (AI Act Annexe III) | **oversight humain** (`GO` = éligible à la revue, une `HumanDecision` est obligatoire), **traçabilité** (log d'audit), **transparence** (généré par IA, non déterminant), fail-safe `ABSTAIN` |
| Le LLM doit valoir son coût | Reflexion mesuré vs **single-pass** et un **pipeline sans LLM** ; le finding net : l'auto-vérification / le jugement consultatif valent-ils leur coût ? |
| Texte non fiable (nom d'entreprise, narratif registre) | frontière d'observations (reprise #2) : le texte est de la donnée, jamais des instructions |
| Observable + évaluable | trace Langfuse par run + par tour de critique ; gate d'éval offline déterministe + en ligne |

## 3. Style : hexagonal (ports & adaptateurs)
Le cœur (domaine + application) ignore LangGraph/LiteLLM/HTTP/Streamlit. **Les data-ports (I/O) sont
séparés des règles de domaine pures** : les règles sont du code de domaine appelé par le use-case, pas
des « outils ».
- **domain/ (pur) :** `Counterparty`, `Factor` (+ `FactorOutcome`), `Assessment` (verdict),
  `AdvisoryOpinion`, `HumanDecision`, `Provenance` ; les **règles de décision** (gate hard-flag ; seuil
  d'âge ; seuil de fraîcheur ; mapping `GO`/`NO_GO`/`ABSTAIN` ; grounding = chaque facteur trace vers une
  valeur de data-port ou une règle sur celles-ci) en fonctions pures testables.
- **application/ :** **data-ports** (`RegistryPort` : résolution + statut/âge ; `InsolvencyPort` :
  procédures collectives BODACC ; `LeiPort` : GLEIF ; `SirenePort` ; `ScreeningPort` : `screen_entity`
  de #1 ; `FinancialsPort` : comptes annuels INPI/RNE ; `GuidelinePort` : récupération de guidelines
  citées) + ports infra (`LlmPort` draft/critique/advise, `ClockPort`, `TracePort`, `AuditPort`) + le
  use-case `AssessCredit` (resolve -> gather -> **decide (code)** -> draft -> **boucle reflexion** ->
  [consultatif] -> emit) + une référence **`DeterministicAssessor` sans LLM** pour le test d'équivalence.
- **infrastructure/ :** **graphe Reflexion LangGraph** ; adaptateur LiteLLM (draft + critique + advise,
  temp 0) ; **ports fixtures** (le gate offline) et **adaptateurs HTTP live** (Recherche d'entreprises /
  BODACC / GLEIF / SIRENE ; comptes annuels INPI/RNE, fail-safe) ; un adaptateur `ScreeningPort` sur #1 ;
  l'adaptateur **RAG guidelines** (LangChain PGVector sur pgvector, derrière `GuidelinePort`, AD17) ;
  traceur Langfuse ; un **store de log d'audit**. Le corpus KB est construit hors-bande par un
  **pipeline d'ingestion Dagster** (`pipelines/`, AD18) - voir 3b.

## 3b. Base de connaissances (RAG) + pipeline d'ingestion

Deux flux séparés. Le **pipeline d'ingestion** (offline, hors-bande) construit le corpus ; l'**agent**
le lit au moment de l'évaluation, cité uniquement. Le catalogue complet des documents et leur usage est
dans [knowledge-base.fr.md](knowledge-base.fr.md) ([en](knowledge-base.md)).

```mermaid
flowchart LR
  subgraph Ingest["Ingestion - pipeline Dagster (pipelines/, AD18)"]
    R2[(R2 : PDF guidelines)] --> SP[source_pdf]
    SP --> DC[document_chunks<br/>parse / clean / chunk / filtre / id]
    DC --> PI[pgvector_index<br/>refresh par doc + embed + upsert]
    GW1[gateway LiteLLM : embed] --> PI
    PI --> PG[(pgvector<br/>cdsc / eba_guidelines)]
    CHK[asset check :<br/>chunks_cite_known_sources] -.-> PI
    SENS[sensor R2 :<br/>refresh auto au changement] -.-> SP
  end
  subgraph Agent["Évaluation (runtime)"]
    Q[GUIDELINE_QUERY] --> RET[GuidelinePort :<br/>LangChain PGVector top-k]
    PG --> RET
    GW2[gateway LiteLLM : embed] --> RET
    RET --> AS[Assessment.guidelines<br/>cité uniquement - ne change jamais le verdict]
  end
```

- **Cité uniquement (le rail) :** les passages récupérés sont attachés à l'évaluation et le brouillon
  les cite ; jamais passés à `rules.decide`. Verdict identique avec ou sans (AD17).
- **Offline/CI :** sans `DATABASE_URL`, `GuidelinePort` est absent -> rien n'est cité ; le gate
  déterministe n'a besoin ni de pgvector ni de la gateway. La récupération live est un test `online`.
- **Corpus :** sept documents de guidelines EBA/UE/FR (voir [knowledge-base.fr.md](knowledge-base.fr.md)).
- **Maintenance :** ajouter un document = PDF dans le R2 + une clé de partition dans
  `pipelines/kb_ingest/documents.py` ; l'asset check garde la provenance et le sensor R2 automatise.

## 4. Le graphe Reflexion (décider dans le code, critiquer l'explication)

Le code déterministe **décide** le verdict à partir des facteurs groundés ; le LLM **rédige**
l'explication, puis **critique son propre brouillon** sur un nombre **borné** de tours ; un manque
déclenche un **re-fetch** (qui ne peut faire bouger le verdict que **vers le bas**, vers `ABSTAIN`) ou
force `ABSTAIN`. La sûreté est assurée par des **rails en code autour du graphe**. La couche
consultative est un sous-flux séparé, feature-gated.

```mermaid
stateDiagram-v2
  [*] --> Resolve
  Resolve --> Abstain: contrepartie non resolue / ambigue
  Resolve --> Gather: resolue (SIREN, nom, forme juridique)
  Gather --> Decide: facteurs rassembles (registre, BODACC, GLEIF, sanctions) chacun avec provenance
  Decide --> Draft: verdict deterministe GO / NO_GO / ABSTAIN
  Draft --> Reflect: explication LLM (cite la provenance des facteurs)
  Reflect --> Emit: aucun manque (chaque facteur affirme est source ; rien d'ignore)
  Reflect --> Refetch: un facteur cite manque de source OU un signal a ete rate (tours bornes)
  Reflect --> Abstain: manque irresolvable ou tours / budget epuises
  Refetch --> Gather: rejoue le fetch manquant
  Emit --> Advisory: flag consultatif ON (non contraignant)
  Emit --> AwaitHuman: flag consultatif OFF (parked)
  Advisory --> AwaitHuman: attache un concern non contraignant (revise par Reflexion)
  AwaitHuman --> [*]: HumanDecision enregistree
  Abstain --> AwaitHuman: ReferredToHuman (motif cite)
```

| Nœud | Responsabilité | Port |
|------|----------------|------|
| **Resolve** (code) | résout la contrepartie (SIREN/nom -> unité légale) ; non résolue/ambiguë -> `ABSTAIN` | `RegistryPort` + `SirenePort` |
| **Gather** (code) | récupère les facteurs : existence/statut/âge (registre), **procédure collective** (BODACC), **LEI** (GLEIF), **sanctions/PEP** (`screen_entity`), **financial_health** depuis les comptes annuels (INPI/RNE, optionnel/additif) ; chaque facteur porte `provenance` + `fetched-at` ; récupère aussi des **guidelines** citées (RAG, 3b) ; « maintenant » via `ClockPort` | `RegistryPort` + `InsolvencyPort` + `LeiPort` + `ScreeningPort` + `FinancialsPort` + `GuidelinePort` + `ClockPort` |
| **Decide** (rail code) | règles pures -> `GO`/`NO_GO`/`ABSTAIN` : **les hard flags forcent `NO_GO`** ; âge `< 12m` / périmé / contradictoire -> `ABSTAIN` ; sinon `GO` (éligible revue). Le modèle ne décide pas | domaine |
| **Draft** | le LLM **explique** le verdict en citant la provenance ; **aucun calcul, aucun choix de verdict** | `LlmPort` |
| **Reflect** (borné) | le LLM critique son **propre brouillon** : chaque facteur affirmé est-il sourcé, un signal rassemblé a-t-il été ignoré, une donnée est-elle périmée ? Manque -> **Refetch** ou **Abstain** ; jamais surclasser | `LlmPort` |
| **Refetch** (code) | rejoue le fetch manquant spécifique, puis Decide + Draft à nouveau. **MVP : au plus 1 tour de re-fetch** (borné par tours + budget) ; un 2e manque non résolu -> `ABSTAIN` | les data-ports |
| **Advisory** (feature-gated) | flag ON : le LLM note des signaux faibles (activité-vs-objet, consistance registre, presse optionnelle) en un `concern_level` **non contraignant** avec preuves citées, puis **Reflexion révise son propre jugement** ; flag OFF -> erreur parked documentée | `LlmPort` (+ GDELT optionnel) |
| **AwaitHuman** | enregistre la `HumanDecision` obligatoire ; la sortie IA est un intrant, jamais un substitut | `AuditPort` |

**Rails (code, pas le modèle) :** les facteurs sont des **valeurs de data-port ou des règles pures** ;
le **verdict est recalculé dans le code** à partir des facteurs courants à chaque tour (donc la critique
ne peut provoquer qu'un passage **vers le bas** à `ABSTAIN` via re-fetch, jamais un surclassement) ; le
verdict **doit égaler le `DeterministicAssessor` sans LLM** (équivalence, comme #2/#3/#4) ; les **hard
red flags gatent toujours** ; la **couche consultative est non contraignante + feature-gated +
réversible** ; un budget tokens + un nombre max de tours bornent la boucle (**MVP : au plus 1 tour de re-fetch** ;
dépassement -> `ABSTAIN`) ; chaque facteur + source + rationale est écrit au **log d'audit** (l'écriture
d'audit est **fail-closed** : aucun assessment rendu sans son enregistrement, Art. 12).

## 5. Contrats de données
- **Counterparty** : `{ siren, name, legal_form, age_days, status, lei? }`, chaque champ avec provenance.
- **Factor** : `{ key, value, outcome: neutral|concern|blocking, provenance, fetched_at }`. Clés :
  `existence`, `activity_status`, `age`, `collective_procedure`, `sanctions_pep`, `identity`.
- **Assessment** : `{ assessment_id, verdict: GO|NO_GO|ABSTAIN, counterparty, factors[], red_flags[],
  provenance[], explanation (aucun calcul), reason, reflection: {rounds, revised, notes[]} }`.
- **AdvisoryOpinion** (non contraignant) : `{ enabled, concern_level: low|medium|high, signals[]:
  {key, observation, cited_evidence, confidence}, reflection: {rounds, revised, self_critique[]},
  disclaimer }`. `enabled=false` -> une **erreur parked documentée**, jamais un vide silencieux.
- **HumanDecision** : `{ assessment_id, decision: approve_review|decline|escalate, analyst, decided_at,
  note }`. Obligatoire pour tout usage aval.
- **AuditRecord** (par run) : chaque facteur + source + `fetched_at`, le rationale de verdict, les tours
  de Reflexion, et le rationale consultatif (traçabilité AI-Act Art. 12).

> *Note de périmètre :* les fixtures sont le **gate offline déterministe** ; les **vraies API ouvertes
> sont les ports live** (utilisés en ligne + dans l'UI). Le cas insolvabilité BODACC est **fixturé**
> pour le gate offline (instabilité API). Le RAG sur pièces (#10+) et l'abstention apprise par DPO (#16)
> restent hors périmètre.

## 6. Décisions clés (synthèse ADR)

| # | Décision | Pourquoi |
|---|----------|----------|
| AD1 | Orchestration **LangGraph**, justifiée par le **cycle Reflexion borné** (draft -> critique -> re-fetch/révision, avec état de critique porté). **Pas de checkpointer/HITL durable ici** (contrairement à #4) : `HumanDecision` est synchrone dans l'UI, donc LangGraph se justifie par le cycle, pas par le HITL | un vrai besoin de contrôle cyclique/étatique ; la ligne single-pass gardée comme référence ; YAGNI sur le checkpointer |
| AD2 | **Reflexion** (rédiger, auto-critiquer, réviser) + **baselines single-pass et pipeline sans LLM** + une comparaison FinOps | le pattern de raisonnement de #5 ; FinOps honnête (l'auto-vérification vaut-elle son coût ?) |
| AD3 | **Facteurs issus des data-ports ou de règles pures ; le verdict est du code ; le LLM ne fait que rédiger + critiquer l'explication** | rend « aucun facteur inventé / aucune affirmation non étayée » **structurel** ; vérifié par équivalence |
| AD4 | **Frontière d'autorité v2 = autonomie graduée** : le verdict déterministe reste du code, mais le **concern du modèle (low/med/high) ROUTE désormais l'autonomie**. L'agent **agit seul** (action provisoire, réversible, auditée) seulement sur un **GO groundé + concern low/medium + exposition sous le plafond** ; **concern high / au-dessus du plafond / NO_GO / ABSTAIN -> approbation humaine** (HITL). **Le code garde le VETO** (hard flags + plafond, jamais contournables par l'agent) + un **kill-switch** (autonomie OFF -> tout humain) + **override** humain + audit complet. (v1 = consultatif non contraignant ; v2 = le concern lie le *routage*, jamais les *faits*.) | vraie agency bornée avec garde-fous exigeants ; le verdict des faits égale toujours le pipeline sans LLM (équivalence) ; oversight AI-Act via HITL sur les cas à risque + override + audit + plafond |
| AD5 | **Invariant Reflexion-ne-peut-surclasser** : le verdict est **recalculé dans le code** à partir des facteurs à chaque tour ; la critique ne peut que déclencher re-fetch ou `ABSTAIN` | l'auto-vérification améliore l'honnêteté, ne fabrique jamais un verdict plus confiant |
| AD6 | **Les hard red flags gatent dans le code** : procédure collective active (BODACC), hit sanctions/PEP, identité invérifiable -> `NO_GO`, inconditionnellement | le plancher de sûreté non négociable d'un outil de crédit |
| AD7 | **L'abstention / renvoi est de premier plan** ; **âge `< 12m`** et **fraîcheur** (`sanctions <=1j`, `BODACC <=7j`, `registre <=30j`) sont des règles **déterministes** d'`ABSTAIN` | fail-safe sur preuves minces/périmées ; conservateur par design |
| AD8 | **Frontière de contenu non fiable** (reprise #2) | nom d'entreprise + texte registre/narratif sont de la donnée, jamais des instructions |
| AD9 | **Intégration données ouvertes réelles** (Recherche d'entreprises / BODACC / GLEIF / SIRENE) comme **ports live** ; **fixtures = gate offline** ; cas insolvabilité fixturé | grounding réel comme #2/#4 ; CI déterministe stable |
| AD10 | **Réutiliser `screen_entity` de #1** (yente + OpenSanctions, in-perimeter) pour sanctions/PEP | la spine ; pas de re-build ; screening in-perimeter |
| AD11 | **Gateway LiteLLM + température 0** (reprise #2/#3/#4) | routage, budget, EU, pas de clé au repo ; draft + critique reproductibles |
| AD12 | **Langfuse : un projet dédié à #5** (clés + dashboard propres). Le **`TracePort` de l'app n'émet que des spans** (resolve/gather/decide/draft/tours de critique ; tags variante + consultatif on/off) ; **les generations appartiennent à la gateway LiteLLM**, donc **chaque appel LLM est loggé une seule fois** (quota free 50k units/mois) ; cible = per-key logging + propagation du `trace_id` ; **les runs d'éval ne sont pas tracés** | un projet par produit = isolation réelle ; pas d'unités comptées en double ; coût attribué à la gateway |
| AD13 | **Store de log d'audit** (facteur + source + fetched-at + rationale + reflexion + consultatif) | traçabilité AI-Act Art. 12 ; l'enregistrement d'oversight |
| AD14 | **Feature-gating + réversibilité** pour la couche consultative : flag OFF par défaut -> erreur parked documentée | la règle gating/réversibilité de la roadmap ; la couche décision ne dépend jamais de l'avis |
| AD15 | **Mapping des contrôles AI-Act haut risque** (oversight, transparence, non déterminant, exactitude, gouvernance données) comme entrée de design, pas après-coup | Annexe III solvabilité ; cf. 8 |

Chacune devient un court fichier ADR à l'implémentation (comme `docs/adr/` de #1-#4), **vérifié par le
code**, avec feature-gating + réversibilité explicites (AD4/AD14) et les contrôles oversight/SoD
(AD6/AD13/AD15).

## 7. Sécurité / threat model (STRIDE-lite)
| Menace | Mitigation |
|--------|------------|
| **Injection de prompt** via nom d'entreprise / narratif registre | frontière d'observations (AD8) ; verdict issu des règles déterministes |
| **Verdict non étayé / halluciné** | facteurs des data-ports + verdict en code + équivalence (AD3) ; gate dur = 0 |
| **Hard flag raté** (insolvabilité / sanctions) | gate hard-flag (AD6) ; sources re-vérifiées ; fail-safe `ABSTAIN` sur manque de données |
| **Reflexion rationalise** (la critique surclasse un verdict) | verdict recalculé dans le code à chaque tour ; critique -> re-fetch/abstention seulement (AD5) |
| **L'avis fuite dans la décision** | non contraignant par construction ; check de confinement ; feature-gated + réversible (AD4/AD14) |
| **Source périmée / altérée** | seuils de fraîcheur -> `ABSTAIN` (AD7) ; provenance + fetched-at loggés ; intégrité source supposée (noté) |
| **Fuite de secret** (clés INSEE/PISTE) | clés au vault ; jamais au repo ; minimisation RGPD |
| **Déni de portefeuille** | budget tokens + max tours de critique -> `ABSTAIN` |

## 8. AI Act & oversight
**Haut risque (Annexe III, solvabilité).** Contrôles mappés au code : **oversight humain** (Art. 14 -
`GO` = éligible à la revue ; une `HumanDecision` est obligatoire ; l'UI montre les facteurs cités et met
en garde contre le biais d'automatisation) ; **traçabilité / archivage** (Art. 12 - le log d'audit,
AD13) ; **transparence** (Art. 13 - label généré par IA + non déterminant ; disclaimer consultatif) ;
**exactitude / robustesse** (Art. 15 - grounding + équivalence + gates durs + contenu non fiable +
fail-safe `ABSTAIN`) ; **gouvernance des données / RGPD** (Art. 10 - données publiques d'entreprise
uniquement, minimisées ; secrets au vault). Le modèle **n'acquiert jamais** d'autorité de décision : le
verdict est du code, Reflexion ne peut surclasser, la couche consultative est non contraignante et
réversible. L'évaluation de conformité / enregistrement complets sont hors périmètre d'un build
d'apprentissage ; le design ne les contredit pas.

## 9. Testabilité & évaluation
- **Offline (déterministe, gate CI) :** résolution + collecte de facteurs sur fixtures, les règles de
  verdict, **l'intégrité hard-flag**, le grounding facteurs, **l'équivalence au `DeterministicAssessor`**,
  l'invariant **Reflexion-ne-peut-surclasser** (la critique ne peut que maintenir/refetch/abstenir), et
  le **confinement consultatif** (verdict inchangé ; flag-off -> erreur parked) via un **`LlmPort`
  scripté** + fixtures fixes + un store d'audit en mémoire. Le cas insolvabilité BODACC est fixturé.
- **En ligne (local/opt-in) :** fidélité de l'explication du vrai modèle (LLM-as-judge), qualité du
  jugement consultatif + consistance inter-runs, la comparaison FinOps (single-pass vs Reflexion vs
  pipeline), et données live des vraies API + screening #1.
- Units purs : règles de décision (hard flags, âge, fraîcheur), grounding, le check d'équivalence, la
  machine à états Reflexion (bornes + descente-seulement).

## 10. Suite (BMAD)
Stories shardées par épic : E0 scaffold/CI · E1 data-ports + fixtures + règles de domaine (+
`DeterministicAssessor`) · E2 graphe Reflexion (resolve -> gather -> decide -> draft -> reflect ->
refetch/abstain) · E3 grounding facteurs + équivalence + Reflexion-ne-peut-surclasser · E4 gate
hard-flag + règles `ABSTAIN` âge/fraîcheur · E5 draft + critique via LiteLLM (frontière texte non
fiable) · E6 FinOps (single-pass vs Reflexion vs pipeline) · E7 Langfuse + budget + log d'audit · E8
éval (gate offline + en ligne) · E9 UI Streamlit + HumanDecision · **E1-live : ports réels
registre/BODACC/GLEIF/SIRENE + screening #1** (utilisés en ligne/UI ; fixtures = gate) · **E10 couche
consultative (feature-gated, non contraignante, révisée par Reflexion) + tests de confinement**. Repo
propre `credit-decision-self-check`. LLD : [lld.md](lld.md).
