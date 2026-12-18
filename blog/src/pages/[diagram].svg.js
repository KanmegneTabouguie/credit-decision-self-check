import { views, diagram } from '../layouts/diagrams.js'
export function getStaticPaths() {
  return views.flatMap((name) =>
    ['fr', 'en'].map((lang) => ({ params: { diagram: name + '-' + lang } })),
  )
}
export function GET({ params }) {
  const [name, lang] = params.diagram.split('-')
  return new Response(diagram(name, lang), {
    headers: { 'Content-Type': 'image/svg+xml' },
  })
}
