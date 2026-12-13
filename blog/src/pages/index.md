---
layout: ../layouts/Post.astro
title: "J'ai laissé un modèle décider un crédit tout seul, puis j'ai construit les garde-fous qui rendent ça défendable"
description: "Un pré-examen de crédit TPE-PME sur de vraies données publiques françaises. Par défaut, le code décide et chaque facteur est sourcé. En option, le modèle décide vraiment - encadré par un plancher sanctions, un shadow déterministe et un kill-switch. La trouvaille honnête : sur un run réel, le modèle a divergé, et le shadow l'a vu."
---

<p class="tag">Ingénierie IA</p> <p class="tag">Crédit & conformité</p> <p class="tag">EU AI Act</p>

# J'ai laissé un modèle décider un crédit tout seul, puis j'ai construit les garde-fous qui rendent ça défendable

<p class="lead">Le projet #5 est le premier de mon parcours où le modèle décide vraiment. Le crédit est
un usage "haut risque" au sens de l'EU AI Act, donc je n'ai pas interdit l'autonomie : je l'ai
encadrée. La leçon : on ne rend pas un modèle sûr en lui faisant confiance, on le rend sûr en
supposant qu'il se trompera.</p>

## Le problème, en une phrase

À partir d'une contrepartie (SIREN ou nom) et d'une exposition demandée, produire un pré-examen de
crédit **groundé et cité** : `GO` (éligible à une revue humaine), `NO_GO` (drapeau rouge dur) ou
`ABSTAIN` (preuves insuffisantes, on renvoie à un humain) - sur de vraies données publiques
(Recherche d'entreprises, BODACC, GLEIF, comptes annuels INPI) et **sans jamais inventer un facteur**.

## L'app, en vrai

![L'app : OMEGA SARL -> NO-GO, drapeau rouge financial_health=negative_equity (comptes annuels INPI), chaque facteur sourcé, et la décision humaine obligatoire](/credit-decision-self-check/proof/streamlit.png)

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

<div class="card">

**Reflexion ne peut jamais rehausser un verdict.** Le modèle rédige et **auto-critique**
l'explication (brouillon -> critique -> révision, borné). Mais comme le verdict est recalculé par le
code à chaque tour, l'auto-critique ne peut que **maintenir, re-fetcher ou abstenir**, jamais
transformer un `NO_GO`/`ABSTAIN` en `GO`. Une gate d'équivalence le prouve : verdict du graphe ==
pipeline sans LLM.

</div>

## La preuve, mesurée

![Métriques : 27 cas golden gatant la CI, 80 tests hors-ligne, 0 affirmation non étayée, 1 run autonome sur 3 a divergé (le shadow l'a vu), une KB de 7 documents sur pgvector avec Recall@3 = 1.00, et le verdict en code incluant les capitaux propres négatifs](/credit-decision-self-check/proof/metrics-card.png)

Le verdict est **identique** entre le pipeline, le simple passage et Reflexion (c'est la gate
d'équivalence). Donc **Reflexion ne rapporte rien sur la décision** : son coût (195 -> 432 -> 669
tokens) est un **pari sur la qualité** de l'explication, pas sur le verdict.

## Comme un analyste : il consulte des guidelines (cité seulement)

Un vrai analyste ne lit pas que des données, il consulte les guidelines du régulateur. L'agent a donc
une **base de connaissances** de **7 documents** (EBA sur l'octroi, la définition du défaut, les NPE,
l'ESG ; l'EU AI Act ; une notice ACPR et le code de cotation de la Banque de France) - un **vrai
vector store pgvector**, interrogé en top-k sémantique.

<div class="card">

**C'est le seul endroit où j'ai pris LangChain, et exprès.** Ma règle de choix de framework est "la
couche la plus basse qui marche" : pour l'orchestration, LangGraph suffit (j'ai écarté LangChain sur
#2/#3/#4). Mais pour du **vrai RAG**, les loaders/splitters/vector stores de LangChain *sont* la couche
la plus basse qui marche - alors je les prends, mais **derrière un port** (le cœur n'importe jamais
LangChain). L'ingestion est un **pipeline Dagster** (PDF du R2 -> parse/chunk -> embed -> pgvector),
partitionné par document, avec un asset check (chaque chunk cite une source connue) et un sensor R2.
Qualité mesurée : **Recall@3 = 1.00** sur 7 requêtes ciblées. Et surtout : **cité seulement** - les
guidelines ne touchent jamais le verdict.

</div>

## La bascule : le premier vrai agent du parcours

Jusqu'ici (#2, #3, #4), le code décidait toujours : c'étaient des *workflows*. #5 ajoute, **en
option et désactivable**, un mode où le **modèle choisit lui-même ses outils et fixe le verdict**
(une boucle de tool-calling). C'est la première vraie bascule workflow -> agent du parcours.
Distinction détaillée [ici](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

<div class="card">

**L'autonomie n'est pas interdite, elle est encadrée.** Quatre garde-fous, tous en code :
un **kill-switch** (OFF par défaut, donc tout remonte à un humain tant qu'on ne l'arme pas) ; un
**plancher sanctions légal** (un `GO` du modèle sur un hit sanctions devient `NO_GO` - prêter à une
partie sanctionnée est illégal, ce n'est pas un jugement de crédit) ; un **shadow déterministe** qui
tourne en parallèle, **journalise chaque divergence** sans jamais l'emporter ; une **boucle bornée**
et un **audit** complet.

</div>

## La trouvaille honnête : le modèle a divergé, le shadow l'a vu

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

## Comment c'est construit

- une architecture **hexagonale** : le cœur (règles + grounding) ignore LangGraph / LiteLLM /
  LangChain / les API publiques ; on branche via des **ports** ;
- **LangGraph** orchestre la boucle Reflexion bornée, **LiteLLM** (température 0) fait draft/critique
  et le tool-calling, **LangChain** uniquement la couche RAG (derrière un port) ;
- un **pipeline de données Dagster** pour l'ingestion de la KB (partitionné par document, asset check
  + sensor R2), sur le **Postgres + pgvector partagé** du shared-infra ;
- une **politique de crédit as-config** (`credit_policy.json` : âge mini, secteurs exclus, plafond
  d'exposition) appliquée comme **veto code**, et les **guidelines** (7 docs EBA/UE/FR dans le R2)
  **citées seulement**, jamais décisionnelles ;
- l'évaluation en **deux maisons** : un golden déterministe en CI (gate dur, 27 cas) et la qualité
  du modèle dans Langfuse (concern + **Recall@3 = 1.00** sur la récupération) ; un **registre de
  prompts versionné** dont l'identité est attachée à chaque génération ; une observabilité Langfuse où
  **chaque appel est journalisé une seule fois**.

## Ce que j'en retire

Donner de l'autorité à un modèle dans un domaine régulé n'est pas un interrupteur, c'est un
**contrat de garde-fous** : oversight (kill-switch, plancher, remontée humaine), traçabilité (audit
+ shadow + divergence) et réversibilité (chaque palier est un flag qui est OFF par défaut). Le design
ne prétend pas être conforme ; il prétend ne pas contredire l'exigence. Et la vraie valeur n'est pas
"l'agent marche" : c'est que, quand il dérive, **on le voit**.
