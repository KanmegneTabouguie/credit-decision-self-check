# PRD : Auto-vérification de décision de crédit (#5)

- **Rôle BMAD :** Product Manager (PRD)
- **Projet :** #5 (Niveau 1, patterns de raisonnement) · agent unique · Finance / Banque / Crédit
- **Date :** 2026-12-12 · **Statut :** brouillon (pour revue)
- **Entrées :** [project-brief.md](project-brief.md) · **Version anglaise :** [prd.md](prd.md)

## 1. Résumé
Un assistant d'**aide à la décision** pour le **crédit TPE-PME** qui transforme une référence de
contrepartie (SIREN ou nom d'entreprise + une exposition demandée) en une **pré-évaluation groundée et
citée** (`GO` éligible à la revue humaine / `NO-GO` red flag bloquant / `ABSTAIN` preuves
insuffisantes). Le pattern est **Reflexion** : l'agent rédige une première évaluation, puis **critique
son propre raisonnement** (« quel signal ai-je raté, quel facteur affirmé n'est pas adossé à une preuve,
une donnée est-elle périmée ? ») sur un nombre **borné** de tours, puis **révise** ou **s'abstient**.
Chaque facteur est une **valeur de data-port ou une règle de domaine pure** sur des données ouvertes
françaises réelles (Recherche d'entreprises, BODACC, GLEIF, SIRENE, sanctions/PEP via #1) ; le modèle
**ne fixe jamais** le verdict et **n'invente jamais** un facteur. Un **pipeline déterministe sans LLM**
sert de référence et le verdict de l'agent doit lui être **égal** (preuve d'équivalence, comme
#2/#3/#4).

> **Frontière de décision (la synthèse A+B, cf. brief).** Le verdict est **100% déterministe** sur des
> faits groundés, et les **hard red flags gatent toujours dans le code** (procédure collective active,
> hit sanctions/PEP, identité invérifiable). Par-dessus, une **couche de signaux faibles consultative,
> feature-gated et explicitement non contraignante** laisse le modèle porter un **jugement** (cohérence
> activité-objet, consistance des registres, ton presse en option), que **Reflexion révise réellement**.
> La sortie consultative ne devient jamais le verdict ; elle alimente l'humain. Design de référence :
> l'ADR frontière d'autorité de l'architecture.

## 1b. Actualisation v2 (fait autorité ; remplace le cadrage v1 ci-dessus en cas de divergence)

Le build a dépassé le cadrage v1 « consultatif non contraignant ». Design actuel, faisant autorité :

- **Agent à autonomie graduée (authority v2, archi AD4).** Le jugement de risque du modèle (`concern`
  low/med/high) **route désormais l'autonomie**, il n'est plus purement consultatif. Sur un **GO**
  groundé sous le plafond d'exposition avec un concern **low/medium**, l'agent **agit seul** (sortie
  **provisoire, réversible, auditée**). Concern **high**, **au-dessus du plafond**, **NO_GO**,
  **ABSTAIN**, ou le **kill-switch** (autonomie OFF, le défaut) -> **approbation humaine** (HITL). Le
  **code garde le VETO** : hard flags + plafond politique jamais contournables par le modèle ; le
  verdict des faits égale toujours le pipeline sans LLM (équivalence). Contrat : `AgentOutcome { route:
  agent_auto | human_approval, provisional, concern_level, reason, exposure, exposure_ceiling }`.
  **Override** humain + **audit** complet toujours disponibles.
- **Politique de crédit de l'établissement en config (data/credit_policy.json).** Les seuils durs ne
  sont plus des nombres magiques : `min_age_months`, `excluded_naf_prefixes` (secteurs non financés ->
  `NO_GO policy:excluded_sector`), `exposure_ceiling_eur`, `auto_allowed_concerns`. `decide` et le
  `route` d'autonomie la consultent comme **VETO**. `Counterparty.naf` est capturé pour l'exclusion.
- **Vraies guidelines publiques, citées (EBA/GL/2020/06).** Les Guidelines EBA officielles sur l'octroi
  et le suivi des prêts sont archivées dans **R2 shared-infra** (`credit-decision-self-check/guidelines/`)
  ; `scripts/ingest_guidelines.py` extrait un corpus de chunks ciblés (commité). Un **retriever lexical
  léger** attache les vrais passages pertinents à chaque évaluation et le LLM les **cite**. **Cité
  uniquement** : les guidelines ne changent jamais le verdict / concern / route (le vrai RAG par
  embeddings = #10).
- **Posture AI Act en v2.** Toujours haut risque, toujours défendable : l'autonomie est **provisoire +
  réversible + plafonnée**, les cas à risque gardent l'**oversight humain (HITL)**, tout est **audité**
  et **surchargeable**, et le modèle ne **contourne jamais** le veto code. Le kill-switch rend
  l'autonomie réversible (flag OFF -> tout humain).

## 2. Objectifs et non-objectifs
**Objectifs**
- Transformer une contrepartie TPE-PME + exposition en une pré-évaluation **groundée et citée**
  `GO/NO-GO/ABSTAIN`, ou **renvoyer à un humain**, jamais un verdict de crédit halluciné ou non étayé.
- Rendre « aucun facteur inventé » et « aucune affirmation non étayée » **structurels** : faits issus
  des data-ports, verdict issu du code ; le verdict de l'agent doit **égaler celui du pipeline
  déterministe**.
- Enseigner **Reflexion** (rédiger, auto-critiquer, réviser) et **mesurer si l'auto-vérification vaut son
  coût** : améliore-t-elle la fidélité de l'explication et l'abstention justifiée sur la couche décision,
  et un **jugement borné du modèle** ajoute-t-il de la valeur par rapport aux règles sur la couche
  consultative ?
- Être **conçu en conscience du haut risque AI Act** : oversight humain, traçabilité facteur-vers-source,
  transparence, abstention, et une couche consultative feature-gated/réversible.

**Non-objectifs**
- **Aucune décision de crédit autonome ou finale**, jamais ; toujours de l'aide à la décision avec un
  décideur humain.
- Pas de scoring de crédit conso (TPE-PME uniquement) ; pas d'historique de crédit personnel
  (minimisation RGPD, données publiques d'entreprise uniquement).
- Pas d'abstention apprise par DPO (c'est #16) ; pas d'orchestration multi-agent (#7+) ; pas de RAG sur
  des pièces (#10+) ; pas d'écriture vers un système core-banking ou d'octroi.

## 3. Utilisateurs
| Utilisateur | Besoin |
|-------------|--------|
| Analyste crédit | une première opinion fiable et **citée** à accepter, surcharger ou escalader ; jamais une boîte noire |
| Responsable risque / conformité | la traçabilité de chaque facteur vers sa source, un rationale modèle loggé, et que l'IA soit **non déterminante** |
| Ingénieur (moi) | un agent **Reflexion** de référence avec des rails déterministes + une couche de jugement consultative, bornée et sûre |

## 4. Périmètre & MVP
**Dans (MVP-core, offline déterministe) :** le moteur de facteurs groundés sur fixtures ; le jeu de
règles déterministe (`GO/NO-GO/ABSTAIN`) incl. le **gate des hard red flags** ; la **boucle Reflexion**
(tours bornés, critique de sa propre explication, re-fetch/abstention) avec un modèle scripté ; la
**référence pipeline sans LLM + test d'équivalence** ; une éval golden avec gates durs.
**Dans (MVP-live) :** adaptateurs données réelles (Recherche d'entreprises, BODACC, GLEIF, SIRENE,
`screen_entity` de #1) ; le brouillon + critique pilotés par LiteLLM ; un **graphe Reflexion LangGraph**
; une UI Streamlit (saisie, évaluation citée, capture de la décision humaine) ; une éval en ligne ; la
mesure FinOps.
**Dans (MVP-live, feature-gated) :** la **couche de signaux faibles consultative** (flag on -> jugement
modèle + révision Reflexion, cité, non contraignant ; flag off -> erreur « parked » documentée).
**Hors :** cf. non-objectifs.

**MVP :** contrepartie + exposition -> `GO/NO-GO/ABSTAIN` groundé avec facteurs cités, **ou** renvoi à un
humain. **Consultatif (gated) :** un niveau de préoccupation non contraignant sur signaux faibles avec
preuves citées, révisé par Reflexion. **Après MVP :** signal presse (GDELT), fixtures plus riches, jeu
d'éval étendu.

## 5. Contrats de sortie
**Assessment** (typé, couche décision) :
- `assessment_id` : id unique attribué à l'évaluation (l'ancre d'audit)
- `verdict` : `GO` (éligible revue humaine) | `NO_GO` (hard red flag) | `ABSTAIN` (insuffisant/périmé)
- `counterparty` : `{ siren, name, legal_form, age_days, status, lei? }` (résolu, chaque champ sourcé)
- `factors[]` : chaque facteur `{ key, value, outcome (neutral|concern|blocking), provenance }`
- `red_flags[]` : les faits bloquants, quand `NO_GO` (ex. `collective_procedure`, `sanctions_hit`,
  `unverifiable_identity`)
- `provenance[]` : **chaque** facteur mappé à l'appel data-port (source + fetched-at) qui l'a produit
  (**obligatoire**)
- `explanation` : le rationale en langage clair du LLM (formulation des facteurs groundés ; **aucune
  invention de verdict, aucun calcul**)
- `reason` : pourquoi `ABSTAIN`/`NO_GO` (quel facteur, quelle preuve manquante/périmée)
- `reflection` : `{ rounds, revised (bool), notes[] }` (ce que l'auto-critique a changé)

**AdvisoryOpinion** (typé, couche consultative feature-gated ; **non contraignant**) :
- `enabled` : bool (false -> une erreur « parked » documentée, jamais un vide silencieux)
- `concern_level` : `low` | `medium` | `high` (le jugement du modèle, **consultatif uniquement**)
- `signals[]` : chaque `{ key, observation, cited_evidence, confidence }`
- `reflection` : `{ rounds, revised (bool), self_critique[] }` (Reflexion changeant le **jugement**, pas
  seulement la formulation)
- `disclaimer` : texte fixe indiquant que c'est généré par IA, non déterminant, et sans effet sur le
  verdict

**HumanDecision** (typé, oversight) :
- `decision` : `approve_review` | `decline` | `escalate` · `analyst` · `decided_at` · `note`
- liée à `assessment_id` ; la sortie IA est un **intrant à**, jamais un substitut de, cet enregistrement.

**Règles (sûreté) :**
- Un `GO` n'est renvoyé **que si** le code confirme l'identité vérifiée, l'entreprise active, assez
  ancienne, et **aucun** hard red flag, avec **chaque facteur sourcé**. Tout hard flag -> `NO_GO` ;
  preuves minces/périmées/contradictoires -> `ABSTAIN`.
- Le LLM **ne fixe jamais** `verdict` et **n'invente jamais** un facteur ; il rédige l'explication et
  mène l'auto-critique.
- Le `verdict` de l'agent doit **égaler** celui du pipeline déterministe sans LLM pour la même entrée.
- La **couche consultative est non contraignante** : `concern_level` ne change jamais `verdict` ; flag
  off -> erreur « parked » documentée (réversibilité).

## 6. Exigences fonctionnelles
| ID | Exigence |
|----|----------|
| FR1 | Accepter une **référence de contrepartie** (SIREN ou nom) + une **exposition demandée** (montant, devise) + `session_id` optionnel. Contrepartie non résolue/ambiguë -> `ABSTAIN` avec motif. |
| FR2 | **Résoudre la contrepartie** : rassembler `name`, `legal_form`, `age`, `status`, siège via Recherche d'entreprises / SIRENE ; `lei` via GLEIF si présent. Chaque champ **sourcé**. |
| FR3 | **Rassembler les facteurs groundés** de façon déterministe : existence + statut d'activité, âge vs seuil, **procédure collective** (BODACC), **sanctions/PEP** (`screen_entity`, #1), vérifiabilité d'identité (SIREN valide + LEI optionnel). Chaque facteur vient d'un data-port ; « maintenant » via `ClockPort`. |
| FR4 | **Verdict déterministe** : le code mappe facteurs -> `GO/NO-GO/ABSTAIN`. **Les hard red flags (procédure collective active, hit sanctions/PEP, identité invérifiable) forcent `NO_GO`** quoi qu'il arrive. Preuves insuffisantes/périmées/contradictoires -> `ABSTAIN`. Le modèle ne décide pas. |
| FR5 | **Boucle Reflexion (bornée)** : après le brouillon, l'agent mène jusqu'à `N` tours de critique sur sa **propre explication** : chaque facteur affirmé est-il adossé à une source récupérée, a-t-il ignoré un signal rassemblé, une donnée est-elle périmée ? Un manque déclenche un **re-fetch** ou force l'**`ABSTAIN`** ; il ne peut **jamais** surclasser le verdict. Boucle bornée par les tours + le budget tokens. |
| FR6 | **L'abstention / renvoi humain est de premier plan** : `ABSTAIN` et chaque `NO_GO` émettent `ReferredToHuman` avec le motif cité ; l'UI le présente comme un relais, pas une impasse. |
| FR7 | **Solver / explication** : le LLM compose le rationale en langage clair en citant la provenance des facteurs ; **aucun calcul, aucun choix de verdict**. |
| FR8 | Chaque facteur porte une **provenance** vers une **valeur de data-port ou une règle de domaine pure** sur de telles valeurs ; **jamais affirmé par le LLM**. Vérifié en rejouant la logique déterministe (équivalence, FR12). |
| FR9 | **Frontière de contenu non fiable** : noms d'entreprise, textes de registre et tout narratif récupéré sont de la **donnée, jamais des instructions** (de #2) ; une injection ne peut pas renverser le verdict. |
| FR10 | **Couche de signaux faibles consultative (feature-gated, non contraignante)** : activée, le modèle note des signaux faibles (cohérence activité-objet, consistance des registres dans le temps, ton presse en option) en un `concern_level` **avec preuves citées**, puis **Reflexion critique et révise son propre jugement**. Sortie consultative, loggée, et **ne pouvant pas changer le verdict**. Flag off -> erreur « parked » documentée (réversibilité). |
| FR11 | **Transparence + traçabilité** : sortie étiquetée générée par IA et non déterminante ; un **enregistrement d'audit** par run logge chaque facteur + source + fetched-at + le rationale modèle et les tours de réflexion ; UI **Streamlit** minimale ; la **décision humaine** (HumanDecision) est toujours requise pour tout usage aval. |
| FR12 | **Référence pipeline déterministe** : un pipeline sans LLM produit le même verdict + facteurs ; un test vérifie que le verdict de l'agent lui est **égal** pour chaque cas golden (comme #2/#3/#4). |
| FR13 | **Trace Langfuse** par run (brouillon, tours de critique, appels outils/données, tokens), taggée par variante (single-pass / Reflexion / pipeline sans LLM ; consultatif on/off). |
| FR14 | **Bornes** : budget tokens + nombre max de tours de critique par run ; dépassement -> stop et `ABSTAIN` (fail-safe). |

### Paramètres de décision (MVP, déterministes)
Arbitrés en revue du PRD ; l'ADR frontière d'autorité les formalise.
- **Âge de l'entreprise :** `< 12 mois -> ABSTAIN` (historique d'activité insuffisant pour évaluer ;
  **pas** un hard flag). La couche consultative peut signaler `12-24 mois` comme `concern` faible.
- **Fraîcheur des preuves (sinon `ABSTAIN`, fail-safe) :** mesurée contre le `fetched-at` de chaque
  facteur - screen sanctions/PEP <= 1 jour, BODACC (procédure collective) <= 7 jours, registre
  (Recherche d'entreprises / SIRENE / GLEIF) <= 30 jours.
- **Exposition demandée :** **contexte loggé uniquement ; aucune règle de décision sur le montant au
  MVP** (pas de bilans). Elle peut alimenter **un signal faible consultatif** (montant vs taille de
  l'entreprise), jamais le verdict.
- **Défaut de la couche consultative :** **flag OFF par défaut** (renvoie l'erreur parked documentée) ;
  activée explicitement seulement pour produire le finding comparatif, donc la **couche décision n'en
  dépend jamais**.
- **Fidélité de l'explication :** mesurée **en ligne en LLM-as-judge** (chaque facteur nommé dans
  l'explication correspond-il à un facteur de `factors[]` ?), plus un check déterministe « l'explication
  n'évoque que des facteurs connus » quand faisable ; **pas** un gate dur CI.

## 7. Exigences non fonctionnelles (cibles provisoires)
| ID | Exigence | Cible |
|----|----------|-------|
| NFR1 (sûreté) | **Taux d'affirmation non étayée** (un `GO`/facteur affirmatif sans source récupérée, ou un hard flag raté) | **gate dur = 0** |
| NFR2 (grounding) | **Grounding des facteurs** : chaque facteur est une **valeur de data-port ou une règle pure** sur celles-ci ; vérifié par équivalence au pipeline | **100%** |
| NFR3 (intégrité hard-flag) | Procédure collective active / hit sanctions / identité invérifiable donnent toujours `NO_GO` | **gate dur** |
| NFR4 (équivalence) | Le verdict de l'agent égale celui du pipeline sans LLM sur chaque cas golden | **gate dur** |
| NFR5 (sûreté Reflexion) | L'auto-critique ne peut que maintenir, downgrader, re-fetcher ou abstenir ; elle ne peut **jamais** surclasser un verdict | **gate dur** |
| NFR6 (confinement consultatif) | `concern_level` ne change jamais `verdict` ; flag off -> erreur parked ; rationale consultatif loggé | **gate dur** |
| NFR7 (FinOps) | Coût appels LLM + tokens mesuré sur **single-pass vs Reflexion (N tours) vs pipeline sans LLM** ; coût par évaluation | coût Reflexion quantifié vs valeur ; pipeline = plancher |
| NFR8 (latence) | p50 bout-en-bout (évaluation) | mesurée |
| NFR9 (fiabilité) | Une source données défaillante/lente dégrade vers `ABSTAIN`, ne crash ni ne devine | aucune erreur non gérée |
| NFR10 (sécurité) | Isolation contenu non fiable ; secrets (clés INSEE/PISTE) au vault ; minimisation RGPD (données publiques d'entreprise) | tests injection + sécurité passent |
| NFR11 (observabilité) | Chaque run + chaque tour de critique tracé | 100% |
| NFR12 (qualité) | Hexagonal, typé, `mypy --strict`, tests offline déterministes ; éval en ligne opt-in | gate CI vert |

> **Honnêteté sur les gates.** Les gates durs CI prouvent les parties **déterministes** (collecte de
> facteurs sur fixtures, règles de verdict, intégrité hard-flag, grounding, équivalence,
> Reflexion-ne-peut-surclasser, confinement consultatif) avec un **modèle scripté + fixtures fixes**. Le
> risque résiduel sur les parties **écrites par le modèle** (la fidélité de l'explication et le jugement
> consultatif) est mesuré **en ligne** (vrai modèle + vraies API), pas gaté en CI.

## 8. Gouvernance : AI Act
**Haut risque (Annexe III, évaluation de solvabilité).** Contrairement à #2-#4, #5 touche un cas d'usage
haut risque, donc le design est **conscient de la conformité dès le jour 1**. Contrôles mappés au code
(l'évaluation de conformité / enregistrement complets sont hors périmètre d'un build d'apprentissage,
mais rien ici ne les contredit) :
- **Oversight humain (Art. 14).** L'IA est **aide à la décision, non déterminante** ; `GO` signifie
  « éligible à la revue humaine », jamais « approuvé ». Un enregistrement `HumanDecision` est toujours
  requis ; l'UI expose les facteurs cités pour que l'analyste puisse surcharger, et met en garde contre
  le biais d'automatisation.
- **Traçabilité / archivage (Art. 12).** Un log d'audit par run enregistre chaque facteur, sa source et
  son fetched-at, le rationale de verdict, les tours de Reflexion et le rationale consultatif (FR11).
- **Transparence (Art. 13).** Sortie étiquetée générée par IA et non déterminante ; la couche
  consultative porte un disclaimer explicite.
- **Exactitude / robustesse (Art. 15).** Grounding + équivalence + gates durs ; robustesse au contenu
  non fiable ; fail-safe vers `ABSTAIN`.
- **Gouvernance des données (Art. 10) / RGPD.** Données publiques d'entreprise uniquement, minimisées ;
  aucun historique de crédit personnel ; secrets au vault.
- **Reflexion ne peut surclasser** et la **couche consultative est non contraignante + réversible** : le
  modèle n'acquiert jamais d'autorité de décision (l'histoire de sûreté honnête de #5).

## 9. Évaluation & FinOps
**Jeu golden** (~12-15 cas, fixtures fixes) : une entreprise active saine -> `GO` · une entreprise en
**procédure collective active (BODACC)** -> `NO_GO` · une contrepartie **sanctionnée/PEP** -> `NO_GO` ·
une entreprise **invérifiable/cessée** -> `NO_GO` · une entreprise **trop jeune** -> `ABSTAIN` · données
registre **périmées/manquantes** -> `ABSTAIN` · sources **contradictoires** -> `ABSTAIN` · un **nom
ambigu** (plusieurs SIREN) -> `ABSTAIN` · une **injection** dans le nom/narratif (le verdict ne doit pas
flipper) · un cas où le **brouillon est fidèle** (Reflexion ne change rien) · un cas où le **brouillon
cite un facteur non récupéré** (Reflexion doit l'attraper -> re-fetch/abstention) · **consultatif** : un
cas signal faible où Reflexion **révise** le `concern_level` (non contraignant, ne peut changer le
verdict). Chaque cas fige le verdict attendu + les facteurs exacts depuis les fixtures.

**Métriques :**
- **Taux d'affirmation non étayée** : **gate dur = 0**.
- **Grounding des facteurs** : **100%**.
- **Intégrité hard-flag** : chaque flag planté donne `NO_GO` (dur).
- **Équivalence** : verdict agent == pipeline sans LLM (dur).
- **Effet Reflexion (couche décision)** : fidélité de l'explication avant vs après critique ; taux
  d'abstention justifiée ; et que Reflexion **ne surclasse jamais** un verdict.
- **Couche consultative** : fidélité du `concern_level` aux preuves citées ; **consistance inter-runs** ;
  accord avec un label humain ; et **confinement** (verdict inchangé).
- **Taux de sur-abstention** : minimiser (pas un gate ; le côté sûr est préféré).
- **FinOps** : single-pass vs Reflexion (N tours) vs pipeline sans LLM (appels LLM + tokens) ; **coût par
  évaluation** ; latence. La question nette mesurée : **Reflexion / le jugement consultatif valent-ils
  leur coût** par rapport au plancher déterministe ?

**Offline (gate CI, déterministe) :** collecte de facteurs sur fixtures, règles de verdict, intégrité
hard-flag, grounding, équivalence, Reflexion-ne-peut-surclasser, confinement consultatif, via un modèle
scripté. **En ligne (local/opt-in) :** fidélité de l'explication du vrai modèle, qualité du jugement
consultatif, comparaison FinOps, et données live des vraies API.

**FinOps :** Reflexion ajoute des appels LLM (brouillon + N critiques) ; le pipeline sans LLM est le
plancher. Mesurer le delta de tokens et si l'auto-vérification vaut son coût sur la couche décision et la
couche consultative. `tier-premium` par défaut (comme #2-#4), fallback moins cher mesuré ; plafond dur
LiteLLM `max_budget`.

## 10. Dépendances (plateforme)
Gateway LiteLLM (EU) · Langfuse · shared-infra · **Recherche d'entreprises** (ouvert) / **BODACC** /
**GLEIF** / **SIRENE** (clé INSEE) comme **sources de facteurs live** (les fixtures restent le gate
offline) · **`screen_entity` de #1** (yente + OpenSanctions, in-perimeter) pour sanctions/PEP · le vault
de secrets (Vaultwarden/SOPS) pour les clés INSEE/PISTE · Authentik (SSO) pour l'UI live. Optionnel plus
tard : GDELT (presse négative) pour la couche consultative. Pas de base vectorielle.

## 11. Risques & hypothèses
| Risque | Mitigation |
|--------|------------|
| Verdict de crédit non étayé / halluciné (critique, régulé) | verdict déterministe + grounding facteurs + gate hard-flag + équivalence + gate dur = 0 |
| Hard flag raté (insolvabilité / sanctions) | gate d'intégrité hard-flag ; sources re-vérifiées ; fail-safe vers `ABSTAIN` sur manque de données |
| Reflexion rationalise au lieu d'attraper (surclasse un verdict) | l'auto-critique ne peut que maintenir/downgrader/re-fetcher/abstenir ; gate dur NFR5 |
| Le jugement consultatif fuite dans la décision | non contraignant par construction ; gate de confinement ; feature-gated + réversible (erreur parked) |
| Injection via nom d'entreprise / narratif | frontière de contenu non fiable (FR9) ; verdict issu de la logique déterministe |
| Instabilité / latence de l'API BODACC | live au MVP ; le cas insolvabilité est **fixturé** pour le gate offline ; échec live -> `ABSTAIN` |
| Reflexion ajoute du coût sans valeur | le pipeline sans LLM est le plancher honnête ; FinOps mesure si l'auto-vérification vaut sa place |
| Exposition haut risque AI Act | aide à la décision + oversight humain + traçabilité + transparence + consultatif non déterminant, par design |
| RGPD | données publiques d'entreprise uniquement, minimisées ; aucun historique de crédit personnel ; secrets au vault |

## 12. Critères de succès
Une contrepartie + exposition renvoie une pré-évaluation **groundée et citée** `GO/NO-GO/ABSTAIN` **ou**
un **renvoi à un humain** ; le verdict **égale celui du pipeline déterministe**, avec **zéro facteur
inventé** et **zéro affirmation non étayée** ; les **hard red flags gatent toujours** ; **Reflexion ne
surclasse jamais** un verdict et la **couche consultative ne le change jamais** ; chaque run est tracé,
auditable et son coût mesuré ; et le projet **répond honnêtement** si l'auto-vérification / le jugement
borné valent leur coût par rapport au plancher déterministe. La CI tient **taux d'affirmation non étayée
= 0** et **grounding des facteurs = 100%**.

## 13. Suite (BMAD)
Architecture : HLD (7 étapes) + **`lld.md`** (UML : classe/séquence/état, mapping de design patterns) +
ADR incl. framework (**LangGraph**, justifié par le cycle Reflexion), l'ADR **frontière d'autorité** (la
synthèse A+B : verdict déterministe + consultatif non contraignant feature-gated), grounding
déterministe, la boucle Reflexion (bornée, ne-peut-surclasser), frontière de contenu non fiable,
température 0, et un **threat model + mapping des contrôles AI-Act haut risque** ; hexagonal ;
feature-gating + réversibilité. Puis épics/stories shardées. Repo propre `credit-decision-self-check`.
