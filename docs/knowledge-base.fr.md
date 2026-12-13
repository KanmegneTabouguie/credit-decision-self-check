# Base de connaissances (corpus de guidelines) et son usage

La base de connaissances de l'agent est un corpus de guidelines prudentielles et reglementaires,
**cite uniquement**. Elle fournit a l'agent du texte de reference a citer pour la transparence ; elle
**ne change jamais le verdict** (le verdict reste `domain/rules.py:decide` sur des faits groundes).
Cette page est le catalogue du contenu de la KB et de la facon exacte dont elle est utilisee, ingeree
et maintenue. Version EN : [knowledge-base.md](knowledge-base.md).

## Les documents (7)

| # | Document | Ref | Source | Role dans l'agent | Langue |
|---|----------|-----|--------|-------------------|--------|
| 1 | Guidelines on loan origination and monitoring | EBA/GL/2020/06 | EBA | evaluation de la solvabilite des PME ; la reference centrale | EN |
| 2 | Guidelines on the application of the definition of default | EBA/GL/2016/07 | EBA | definition du defaut (past due, unlikeliness to pay) | EN |
| 3 | Guidelines on management of non-performing and forborne exposures | EBA/GL/2018/06 | EBA | expositions non performantes / restructurees | EN |
| 4 | Guidelines on the management of ESG risks | EBA/GL/2025/01 | EBA | ESG / climat comme facteur de risque de credit | EN |
| 5 | AI Act - Reglement (UE) 2024/1689 | 2024/1689 | EUR-Lex | le cadre oversight / haut risque de l'IA de scoring | EN |
| 6 | Notice de conformite sur l'octroi et le suivi des prets | - | ACPR | la lecture du superviseur francais sur l'octroi | FR |
| 7 | Code de conduite de l'activite de cotation | - | Banque de France | comment un vrai preteur cote une PME | FR |

Les "Principles for the management of credit risk" de Bale (BCBS) sont un candidat non encore ingere
(le BIS ne sert pas de PDF brut). L'ajouter plus tard = une cle de partition + un PDF dans le R2.

## Comment l'agent l'utilise (cite uniquement)

- **Recuperation :** au moment de l'evaluation, l'agent encode une requete fixe
  (`engine.GUIDELINE_QUERY`) et fait une recherche semantique top-k sur le corpus
  (`infrastructure/langchain_guidelines.py::LangChainPgVectorGuidelines`, LangChain PGVector sur
  pgvector, distance cosinus). Les meilleurs passages sont attaches a l'evaluation et le brouillon du
  LLM doit les **citer**.
- **Jamais decisionnel :** les guidelines ne sont pas passees a `rules.decide`. Le verdict est
  identique avec ou sans passages attaches (prouve par le test cite-uniquement). C'est tout l'interet :
  la KB est de la transparence, pas de l'autorite. Voir
  [learning/concepts/credit-policy-and-guidelines.md](learning/concepts/credit-policy-and-guidelines.md).
- **Hors-ligne / CI :** sans `DATABASE_URL` la KB est desactivee et rien n'est cite (le gate
  deterministe n'a besoin ni de la base ni de la gateway). La recuperation live est un test `online`
  optionnel.
- **Trois niveaux d'autorite, separes :** les ports de donnees nourrissent le verdict deterministe ;
  la politique de credit (`data/credit_policy.json`) est un veto code ; la KB n'est que du contexte cite.

## Ou elle vit

- **Vector store :** Postgres du shared-infra (base `cdsc`, role scope) avec l'extension `pgvector`,
  collection `eba_guidelines`. Embeddings via la gateway LiteLLM partagee (`embed`, 1536-d).
- **PDF sources :** Cloudflare R2 du shared-infra (bucket prive `ikip-dev`, prefixe
  `credit-decision-self-check/guidelines/`). Acces par URL presignee courte duree ou le dashboard
  Cloudflare (buckets prives par design - ADR 0014 d'IKIP).

## Ingestion et maintenance

L'ingestion est un **pipeline d'assets Dagster** (`pipelines/kb_ingest/`, voir
[pipelines/README](../pipelines/README.md) et MISSION-006), partitionne par document :

```
source_pdf  ->  document_chunks  ->  pgvector_index
(download R2)   (parse/clean/chunk/   (refresh par document + embed + upsert,
                 filtre/dedup/id)      par lots & throttle)
```

- **Ajouter un document :** deposer son PDF dans le R2 sous le prefixe guidelines, ajouter une entree
  (cle R2 + filtre de mots-cles) dans `pipelines/kb_ingest/documents.py`, puis materialiser sa
  partition.
- **Gate qualite :** l'asset check `chunks_cite_known_sources` echoue si un chunk cite une source
  absente du registre (detecte la derive avant que l'agent ne cite quelque chose d'intracable).
- **Automatisation :** le sensor `r2_guidelines_sensor` rafraichit la partition d'un document quand son
  PDF change dans le R2.

## Voir aussi
- Decisions : AD17 (RAG pgvector), AD18 (pipeline Dagster), AD19 (facteur financier) dans
  [architecture.fr.md](architecture.fr.md).
- Missions : [MISSION-005](learning/missions/MISSION-005/mission.md),
  [MISSION-006](learning/missions/MISSION-006/mission.md),
  [MISSION-007](learning/missions/MISSION-007/mission.md).
