---
layout: ../layouts/Post.astro
title: "Vérifier une décision de crédit et expliquer ses limites"
description: "Des règles explicites, une explication relue par le modèle et une expérience d’autonomie comparée à une référence."
---

<p class="lead">Le projet #5 est le premier de mon parcours où le modèle décide vraiment. Le crédit est
un usage "haut risque" au sens de l'EU AI Act, donc je n'ai pas interdit l'autonomie : je l'ai
encadrée. La leçon : on ne rend pas un modèle sûr en lui faisant confiance, on le rend sûr en
supposant qu'il se trompera.</p>

## Présentation du projet

### Le problème, en une phrase

À partir d'une contrepartie (SIREN ou nom) et d'une exposition demandée, produire un pré-examen de
crédit **groundé et cité** : `GO` (éligible à une revue humaine), `NO_GO` (drapeau rouge dur) ou
`ABSTAIN` (preuves insuffisantes, on renvoie à un humain) - sur de vraies données publiques
(Recherche d'entreprises, BODACC, GLEIF, comptes annuels INPI) et **sans jamais inventer un facteur**.

### L'app, en vrai

![L'app : OMEGA SARL -> NO-GO, drapeau rouge financial_health=negative_equity (comptes annuels INPI), chaque facteur sourcé, et la décision humaine obligatoire](/credit-decision-self-check/proof/streamlit.png)

## Architecture du système

Le moteur combine les facteurs disponibles et les règles de crédit. Dans le parcours par défaut, le modèle rédige une explication. La base documentaire facultative apporte des citations.

[Document de conception](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/docs/architecture.fr.md)

<div id="architecture-explorer"></div>

### Interfaces et dépendances

| Interface | Adaptateur | Exemple associé |
|---|---|---|
| `RegistryPort` | `HttpRegistry` | `FixtureRegistry` |
| `GuidelinePort` | `LangChain` | `pgvector` |
| `AuditPort` | `InMemoryAudit` | `AuditRecord` |

[Suivre le parcours](#arch-workflow) · [Voir la séquence](#arch-sequence)

## Décisions d’architecture

<div id="decisions"></div>

[Références du projet](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/docs/architecture.fr.md)

<details><summary>Règles de crédit</summary>

Des règles explicites rendent les exclusions testables. Chaque changement de politique exige une mise à jour des références.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/domain/rules.py)

</details>

<details><summary>Référence Python</summary>

Un calcul sans modèle fournit une référence reproductible. Il ne mesure pas la qualité de rédaction.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/application/deterministic.py)

</details>

<details><summary>Reflexion</summary>

La critique peut révéler une preuve manquante. Elle ajoute des appels et peut conduire à une abstention.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/graph.py)

</details>

<details><summary>Recherche documentaire</summary>

La base apporte des passages citables. Sa qualité dépend de l’indexation et du rappel des sources attendues.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/langchain_guidelines.py)

</details>

<details><summary>Routage</summary>

Le niveau de préoccupation peut orienter un dossier vers une personne. Des scénarios à valeur fixe isolent cette règle du modèle.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/application/agent.py)

</details>

<details><summary>Mode autonome</summary>

L’activation explicite permet de comparer un verdict du modèle à la référence. Les deux chemins peuvent diverger.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/application/autonomous.py)

</details>

<details><summary>Audit</summary>

Un journal en mémoire simplifie les tests. La conservation durable demanderait un stockage persistant.

[Voir le code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/audit.py)

</details>

## Par défaut : un workflow déterministe, le code décide

Le verdict n'est pas dans la sortie du modèle. Il est recalculé par du code pur
(`domain/rules.py:decide`) dans un ordre qui est toute l'histoire de sécurité : drapeaux durs ->
politique -> facteur manquant -> preuve périmée -> trop jeune -> sinon GO. Chaque facteur provient
d'un **port de données** avec sa provenance ; un `GO` ne peut exister que si les facteurs requis ont
été lus depuis une source. "Aucune affirmation non étayée" est donc **structurel**. Les drapeaux durs
incluent l'insolvabilité (BODACC), un hit sanctions, une identité cessée, un secteur exclu, et - depuis
les **comptes annuels INPI** - des **capitaux propres négatifs** (un signal de détresse reconnu par la
loi française, pas un score inventé). Un facteur financier absent ne force jamais un ABSTAIN : il est
additif.

<div class="card" data-label="Point clé">

**Reflexion ne peut jamais rehausser un verdict.** Le modèle rédige et **auto-critique**
l'explication (brouillon -> critique -> révision, borné). Mais comme le verdict est recalculé par le
code à chaque tour, l'auto-critique ne peut que **maintenir, re-fetcher ou abstenir**, jamais
transformer un `NO_GO`/`ABSTAIN` en `GO`. Une gate d'équivalence le prouve : verdict du graphe ==
pipeline sans LLM.

</div>

## Comme un analyste : il consulte des guidelines (cité seulement)

Un vrai analyste ne lit pas que des données, il consulte les guidelines du régulateur. L'agent a donc
une **base de connaissances** de **7 documents** (EBA sur l'octroi, la définition du défaut, les NPE,
l'ESG ; l'EU AI Act ; une notice ACPR et le code de cotation de la Banque de France) - un **vrai
vector store pgvector**, interrogé en top-k sémantique.

<div class="card" data-label="Point clé">

**C'est le seul endroit où j'ai pris LangChain, et exprès.** Ma règle de choix de framework est "la
couche la plus basse qui marche" : pour l'orchestration, LangGraph suffit (j'ai écarté LangChain sur
#2/#3/#4). Mais pour du **vrai RAG**, les loaders/splitters/vector stores de LangChain *sont* la couche
la plus basse qui marche - alors je les prends, mais **derrière un port** (le cœur n'importe jamais
LangChain). L'ingestion est un **pipeline Dagster** (PDF du R2 -> parse/chunk -> embed -> pgvector),
partitionné par document, avec un asset check (chaque chunk cite une source connue) et un sensor R2.
Qualité mesurée : **Recall@3 = 1.00** sur 7 requêtes ciblées. Et surtout : **cité seulement** - les
guidelines ne touchent jamais le verdict.

</div>

## Résultats et mesures

Les deux suites de test_eval.py vérifient le verdict et le routage. Les sept questions de recherche documentaire et les six exemples de jugement qualitatif appartiennent à deux jeux distincts.

<figure class="chart"><b>Coût des prompts sur ACME SAS</b>
<div>Python<span><i style="width:0.0%"></i></span><strong>0</strong></div>
<div>Draft<span><i style="width:29.1%"></i></span><strong>195</strong></div>
<div>+1<span><i style="width:64.6%"></i></span><strong>432</strong></div>
<div>+2<span><i style="width:100.0%"></i></span><strong>669</strong></div>
<figcaption>Tokens en entrée pour le moteur seul, une rédaction, puis une ou deux critiques. Les réponses du modèle sont exclues. Ces chiffres mesurent le coût et ne donnent aucune note de qualité.</figcaption></figure>

[Consulter les chiffres](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/bench/TOKENS.md) · [Schéma des tests](#arch-evaluation)

### La preuve, mesurée

[Jeu des 14 verdicts](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/evals/scenarios.yaml) · [Jeu des 8 routages](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/evals/autonomy.yaml)

Le verdict est **identique** entre le pipeline, le simple passage et Reflexion (c'est la gate
d'équivalence). Donc **Reflexion ne rapporte rien sur la décision** : son coût (195 -> 432 -> 669
tokens) est un **pari sur la qualité** de l'explication, pas sur le verdict.

## Sécurité et supervision

En mode autonome, le moteur parallèle signale les divergences. Une règle distincte remplace un GO en cas de signal de sanctions. Cette vue décrit les protections du prototype.

[Explorer les contrôles](#arch-security)

### La bascule : le premier vrai agent du parcours

Jusqu'ici (#2, #3, #4), le code décidait toujours : c'étaient des *workflows*. #5 ajoute, **en
option et désactivable**, un mode où le **modèle choisit lui-même ses outils et fixe le verdict**
(une boucle de tool-calling). C'est la première vraie bascule workflow -> agent du parcours.
Distinction détaillée [ici](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

<div class="card" data-label="Point clé">

**L'autonomie n'est pas interdite, elle est encadrée.** Quatre garde-fous, tous en code :
un **kill-switch** (OFF par défaut, donc tout remonte à un humain tant qu'on ne l'arme pas) ; un
**veto sanctions** (un `GO` du modèle sur un hit sanctions devient `NO_GO`) ; un **shadow déterministe** qui
tourne en parallèle, **journalise chaque divergence** sans jamais l'emporter ; une **boucle bornée**
et un **audit** complet.

</div>

### La trouvaille honnête : le modèle a divergé, le shadow l'a vu

Sur un run réel contre la vraie passerelle, à température 0 :

| Dossier | modèle | final | shadow | divergé | plancher |
|---|---|---|---|---|---|
| ACME SAS | GO | GO | GO | non | non |
| GAMMA SAS | ABSTAIN | ABSTAIN | NO_GO | **oui** | non |
| DELTA SA | NO_GO | NO_GO | NO_GO | non | non (armé) |

Sur GAMMA (procédure collective active), le modèle a répondu `ABSTAIN` alors que les règles disaient
`NO_GO`. Le **shadow l'a capté** et l'a journalisé. Un run antérieur du même dossier convergeait à
`NO_GO` : température 0 **n'est pas** du déterminisme. C'est tout l'intérêt du design : on rend sûr
un décideur non déterministe en supposant qu'il dérive, pas en lui faisant confiance.

## Observabilité

Pour GAMMA SAS, le modèle a produit ABSTAIN et le moteur parallèle NO_GO. Le journal permet de distinguer cet écart d’une décision modifiée par un veto. Un autre essai pourrait donner un résultat différent.

[Implémentation](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/audit.py)

## Tests et intégration continue

La CI compare verdicts, signaux bloquants et routage aux références YAML. La qualité des explications et la recherche en ligne demandent des évaluations complémentaires.

[GitHub Actions](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/.github/workflows/ci.yml) · [Tests](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/tests/test_eval.py)

<details><summary>Reproduire le test hors ligne</summary>

<div data-file="tests/test_eval.py">

```bash
uv run pytest -q tests/test_eval.py
```

</div>

</details>

### Comment c'est construit

- une architecture **hexagonale** : le cœur (règles + grounding) ignore LangGraph / LiteLLM /
  LangChain / les API publiques ; on branche via des **ports** ;
- **LangGraph** orchestre la boucle Reflexion bornée, **LiteLLM** (température 0) fait draft/critique
  et le tool-calling, **LangChain** uniquement la couche RAG (derrière un port) ;
- un **pipeline de données Dagster** pour l'ingestion de la KB (partitionné par document, asset check
  + sensor R2), sur le **Postgres + pgvector partagé** du shared-infra ;
- une **politique de crédit as-config** (`credit_policy.json` : âge mini, secteurs exclus, plafond
  d'exposition) appliquée comme **veto code**, et les **guidelines** (7 docs EBA/UE/FR dans le R2)
  **citées seulement**, jamais décisionnelles ;
- l'évaluation en **deux maisons** : un golden déterministe en CI (gate dur, 14 verdicts et 8 routages) et la qualité
  du modèle dans Langfuse (concern + **Recall@3 = 1.00** sur la récupération) ; un **registre de
  prompts versionné** dont l'identité est attachée à chaque génération ; une observabilité Langfuse où
  **chaque appel est journalisé une seule fois**.

## Ce que j'en retire

Donner de l'autorité à un modèle dans un domaine régulé n'est pas un interrupteur, c'est un
**contrat de garde-fous** : oversight (kill-switch, plancher, remontée humaine), traçabilité (audit
+ shadow + divergence) et réversibilité (chaque palier est un flag qui est OFF par défaut). Le design
ne prétend pas être conforme ; il prétend ne pas contredire l'exigence. Et la vraie valeur n'est pas
"l'agent marche" : c'est que, quand il dérive, **on le voit**.
