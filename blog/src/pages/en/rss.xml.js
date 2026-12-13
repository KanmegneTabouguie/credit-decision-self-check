import rss from '@astrojs/rss';

// English feed for the credit-decision-self-check article. Consumed by the portfolio
// (kanmegne.com/en/blog) for its English locale; links back to the English post.
export function GET(context) {
  return rss({
    title: 'Andre Kanmegne — Engineering notes',
    description:
      'Engineering notes: AI, software engineering, security and platform, explained simply.',
    site: context.site,
    items: [
      {
        title:
          'I let a model decide a credit on its own, then built the guardrails that make it defensible',
        description:
          "An SME credit pre-check on real French open data (Recherche d'entreprises, BODACC, GLEIF, INPI filed accounts). Code decides (hard flags incl. negative equity); a 7-guideline KB on pgvector (ingested by a Dagster pipeline, Recall@3 = 1.00) is cited-only; optionally the model genuinely decides, wrapped in a sanctions legal floor, a deterministic shadow and a kill-switch.",
        pubDate: new Date('2026-12-13'),
        link: '/credit-decision-self-check/en/',
        categories: ['ai', 'credit', 'eu-ai-act', 'reflexion', 'langgraph'],
        content: `
          <p>Project #5 is the first on my roadmap where the model genuinely decides. By default it is a
          deterministic workflow: the verdict is recomputed by code (hard flags, policy, abstention) and
          every factor comes from a data-port with its provenance; Reflexion can only self-critique the
          explanation, never upgrade a verdict (equivalence gate).</p>
          <p>Opt-in and disablable, the model chooses its own tools and sets the verdict. Credit being
          high-risk under the EU AI Act, autonomy is not forbidden but wrapped: a kill-switch (OFF by
          default), a sanctions legal floor (GO + sanctions hit -> NO_GO), a deterministic shadow that
          logs every divergence without overriding, a bounded loop, an audit.</p>
          <p>The honest finding: on a real run at temperature 0, the model diverged on GAMMA (ABSTAIN
          where the rules said NO_GO) and the shadow caught it. Temperature 0 is not determinism. You
          make a non-deterministic decider safe by assuming it drifts. Measured: Reflexion buys nothing
          on the decision (0 / 195 / 432 / 669 tokens, identical verdict); its cost is a quality bet.
          All public and open source.</p>
        `,
      },
    ],
  });
}
