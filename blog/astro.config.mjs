import { defineConfig } from 'astro/config';

// GitHub Pages: served under https://kanmegnetabouguie.github.io/credit-decision-self-check/
// Bilingual (EN + FR): French is the default locale at the root, English under /en/.
export default defineConfig({
  site: 'https://kanmegnetabouguie.github.io',
  base: '/credit-decision-self-check',
  i18n: {
    defaultLocale: 'fr',
    locales: ['fr', 'en'],
    routing: {
      prefixDefaultLocale: false,
    },
  },
});
