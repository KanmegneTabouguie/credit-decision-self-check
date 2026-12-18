export const project = {
  fr: {
    info: [
      [
        'Système',
        'Le moteur combine les facteurs disponibles et les règles de crédit. Dans le parcours par défaut, le modèle rédige une explication. La base documentaire facultative apporte des citations.',
        'src/credit_decision_self_check/app.py',
      ],
      [
        'Ports et adaptateurs',
        'Chaque colonne relie un adaptateur à son interface. Le domaine reste indépendant des services externes.',
        'src/credit_decision_self_check/application/ports.py',
      ],
      [
        'Parcours',
        'Sélectionnez une étape. Ces quatre étapes regroupent les huit nœuds du graphe par défaut. Une identité incertaine peut interrompre le parcours. La reprise sur facteur manquant est bornée.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'Séquence',
        'Trajet simplifié d’un avis dont l’explication est acceptée. Entre le brouillon et le retour, le modèle critique le texte et le code vérifie le résultat.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'Évaluation',
        'Les deux suites de test_eval.py vérifient le verdict et le routage. Les sept questions de recherche documentaire et les six exemples de jugement qualitatif appartiennent à deux jeux distincts.',
        'tests/test_eval.py',
      ],
      [
        'Sécurité',
        'En mode autonome, le moteur parallèle signale les divergences. Une règle distincte remplace un GO en cas de signal de sanctions. Cette vue décrit les protections du prototype.',
        'src/credit_decision_self_check/application/autonomous.py',
      ],
    ],
    steps: [
      [
        'resolve + gather',
        'La recherche identifie la contrepartie puis collecte les facteurs disponibles. Sans identité exploitable, le traitement peut se terminer par une abstention.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'decide',
        'Les règles évaluent les facteurs et les exclusions. Le verdict précède la rédaction du texte.',
        'src/credit_decision_self_check/domain/rules.py',
      ],
      [
        'draft + reflect',
        'Le modèle rédige puis critique l’explication. Si une preuve manque, refetch peut relancer une consultation autorisée avant un nouveau calcul.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'finalize',
        'finalize_emit assemble l’évaluation. Si la critique reste sans solution, finalize_abstain produit une abstention explicite.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
    ],
    stats: [
      ['14', 'Cas de verdict'],
      ['8', 'Cas de routage'],
      ['7', 'Documents de référence'],
      ['1/3', 'Écart observé en mode autonome'],
    ],
    tags: ['Python', 'LangGraph', 'LangChain', 'pgvector', 'Dagster'],
    translated: true,
    system: [
      'Streamlit',
      'Credit assessment',
      'Registre · BODACC',
      'LiteLLM',
      'pgvector',
    ],
    flow: 'Reflexion · parcours par défaut',
    ports: [
      ['RegistryPort', 'HttpRegistry', 'FixtureRegistry'],
      ['GuidelinePort', 'LangChain', 'pgvector'],
      ['AuditPort', 'InMemoryAudit', 'AuditRecord'],
    ],
    hero: 'Reflexion',
    domain: 'Factor · DecisionResult · Assessment',
    core: 'engine → rules',
    security: [
      'Activation explicite',
      'Boucle bornée',
      'Veto sanctions',
      'Audit + shadow',
    ],
    ev: [
      'Verdict',
      'Routage',
      'scenarios.yaml',
      '14 cas',
      'grounding',
      'autonomy.yaml',
      '8 cas',
      'route_accuracy',
    ],
    seq: [
      'Analyste',
      'Reflexion',
      'LiteLLM',
      'Demande',
      'Verdict et facteurs',
      'Brouillon',
      'Évaluation',
    ],
    brief:
      'Dans un des trois essais autonomes publiés, le modèle s’est abstenu alors que le moteur de référence refusait le dossier. Le journal conserve les deux verdicts. Le parcours par défaut calcule toujours sa décision en Python.',
    subtitle:
      'Des règles explicites, une explication relue par le modèle et une expérience d’autonomie comparée à une référence.',
    evidence: 'docs/evaluation.md',
    proof: 'streamlit',
  },
  en: {
    info: [
      [
        'System',
        'The engine combines available factors with credit rules. In the default path the model drafts an explanation. The optional knowledge base supplies citations.',
        'src/credit_decision_self_check/app.py',
      ],
      [
        'Ports and adapters',
        'Each column connects an adapter with its interface. Domain rules stay independent of external services.',
        'src/credit_decision_self_check/application/ports.py',
      ],
      [
        'Workflow',
        'Select a stage. Four stages group the eight nodes of the default graph. An unresolved identity can stop the run. Missing-factor retries are bounded.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'Sequence',
        'Simplified path for an accepted explanation. Between draft and return, the model critiques the text and code checks the result.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'Evaluation',
        'The two test_eval.py suites check verdicts and routing. Seven retrieval questions and six qualitative assessment examples belong to separate datasets.',
        'tests/test_eval.py',
      ],
      [
        'Security',
        'In autonomous mode the shadow engine flags disagreements. A separate rule overrides GO on a sanctions signal. This view describes the prototype controls.',
        'src/credit_decision_self_check/application/autonomous.py',
      ],
    ],
    steps: [
      [
        'resolve + gather',
        'Lookup resolves the counterparty before gathering factors. An unresolved identity can lead to abstention.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'decide',
        'Rules evaluate factors and exclusions. A verdict exists before any explanation is drafted.',
        'src/credit_decision_self_check/domain/rules.py',
      ],
      [
        'draft + reflect',
        'The model drafts and critiques the explanation. If evidence is missing, refetch can repeat a supported lookup before recalculation.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
      [
        'finalize',
        'finalize_emit builds the assessment. An unresolved critique sends the case to finalize_abstain.',
        'src/credit_decision_self_check/infrastructure/graph.py',
      ],
    ],
    stats: [
      ['14', 'Verdict cases'],
      ['8', 'Routing cases'],
      ['7', 'Reference documents'],
      ['1/3', 'Autonomous trials diverging'],
    ],
    tags: ['Python', 'LangGraph', 'LangChain', 'pgvector', 'Dagster'],
    translated: true,
    system: [
      'Streamlit',
      'Credit assessment',
      'Registry · BODACC',
      'LiteLLM',
      'pgvector',
    ],
    flow: 'Reflexion · default path',
    ports: [
      ['RegistryPort', 'HttpRegistry', 'FixtureRegistry'],
      ['GuidelinePort', 'LangChain', 'pgvector'],
      ['AuditPort', 'InMemoryAudit', 'AuditRecord'],
    ],
    hero: 'Reflexion',
    domain: 'Factor · DecisionResult · Assessment',
    core: 'engine → rules',
    security: [
      'Explicit opt-in',
      'Bounded loop',
      'Sanctions override',
      'Audit + shadow',
    ],
    ev: [
      'Verdict',
      'Routing',
      'scenarios.yaml',
      '14 cases',
      'grounding',
      'autonomy.yaml',
      '8 cases',
      'route_accuracy',
    ],
    seq: [
      'Analyst',
      'Reflexion',
      'LiteLLM',
      'Request',
      'Verdict and facts',
      'Draft',
      'Assessment',
    ],
    brief:
      'In one of three published autonomous trials the model abstained while the reference engine declined. The audit log records both outcomes. The default path still calculates the verdict in Python.',
    subtitle:
      'Explicit rules, a model-reviewed explanation and an autonomy experiment compared with a reference.',
    evidence: 'docs/evaluation.md',
    proof: 'streamlit',
  },
}
