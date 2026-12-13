import rss from '@astrojs/rss';

// Single-post feed for the credit-decision-self-check article. Consumed by the
// portfolio (kanmegne.com/en/blog), which aggregates this feed and links back here.
export function GET(context) {
  return rss({
    title: 'Andre Kanmegne — Engineering notes',
    description:
      "Notes d'ingénierie : IA, génie logiciel, sécurité et plateforme, expliquées simplement.",
    site: context.site,
    items: [
      {
        title:
          "J'ai laissé un modèle décider un crédit tout seul, puis j'ai construit les garde-fous qui rendent ça défendable",
        description:
          "Un pré-examen de crédit TPE-PME sur de vraies données publiques françaises (Recherche d'entreprises, BODACC, GLEIF, comptes annuels INPI). Le code décide (drapeaux durs incl. capitaux propres négatifs) ; une KB de 7 guidelines sur pgvector (ingérée par un pipeline Dagster, Recall@3 = 1.00) est citée seulement ; en option le modèle décide vraiment, encadré par un plancher sanctions, un shadow déterministe et un kill-switch.",
        pubDate: new Date('2026-12-13'),
        link: '/credit-decision-self-check/',
        categories: ['ai', 'credit', 'eu-ai-act', 'reflexion', 'langgraph'],
        content: `
          <p>Le projet #5 est le premier de mon parcours ou le modele decide vraiment. Par defaut c'est
          un workflow deterministe : le verdict est recalcule par du code (drapeaux durs, politique,
          abstention) et chaque facteur vient d'un port de donnees avec sa provenance ; Reflexion ne
          peut qu'auto-critiquer l'explication, jamais rehausser un verdict (gate d'equivalence).</p>
          <p>En option et desactivable, le modele choisit lui-meme ses outils et fixe le verdict. Le
          credit etant haut risque au sens de l'EU AI Act, l'autonomie n'est pas interdite mais
          encadree : kill-switch (OFF par defaut), plancher sanctions legal (GO + hit sanctions ->
          NO_GO), shadow deterministe qui journalise chaque divergence sans l'emporter, boucle bornee,
          audit.</p>
          <p>La trouvaille honnete : sur un run reel a temperature 0, le modele a diverge sur GAMMA
          (ABSTAIN la ou les regles disaient NO_GO) et le shadow l'a capte. Temperature 0 n'est pas du
          determinisme. On rend sur un decideur non deterministe en supposant qu'il derive. Mesure :
          Reflexion ne rapporte rien sur la decision (0 / 195 / 432 / 669 tokens, verdict identique) ;
          son cout est un pari sur la qualite. Tout est public et open source.</p>
        `,
      },
    ],
  });
}
