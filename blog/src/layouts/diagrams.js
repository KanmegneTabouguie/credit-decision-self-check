import { project } from './project'
import { readFileSync } from 'node:fs'

export const views = [
  'system',
  'hexagon',
  'workflow',
  'sequence',
  'evaluation',
  'security',
]
const icons = Object.fromEntries(
  [].map((id) => [
    id,
    readFileSync(
      new URL('../../../docs/assets/' + id + '.png', import.meta.url),
    ).toString('base64'),
  ]),
)
export function diagram(name, lang) {
  const t = (fr, en) => (lang === 'en' ? en : fr)
  const colors = ['#174ccd', '#6841b8', '#057564', '#405675']
  const fills = ['#edf3ff', '#f4efff', '#e3f7f3', '#ffffff']
  const out = []
  function text(x, y, label, size = 16, color = 3, weight = 600) {
    out.push(
      `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" fill="${colors[color]}">${label}</text>`,
    )
  }
  function box(x, y, w, title, sub = '', color = 0, icon = '') {
    out.push(
      `<rect x="${x - w / 2}" y="${y - 32}" width="${w}" height="64" rx="12" fill="${fills[color]}" stroke="${colors[color]}" stroke-width="1.5"/>`,
    )
    if (icon)
      out.push(
        `<image x="${x - w / 2 + 9}" y="${y - 15}" width="30" height="30" href="data:image/png;base64,${icons[icon]}"/>`,
      )
    const cx = x + (icon ? 14 : 0)
    text(
      cx,
      y + (sub ? -3 : 6),
      title,
      Math.min(18, Math.floor(((w - 16) * 1.78) / title.length)),
      color,
      700,
    )
    if (sub) text(cx, y + 18, sub, 14, 3, 400)
  }
  function line(d, dash = false, arrow = true) {
    out.push(
      `<path d="${d}" stroke="#587199" stroke-width="2" fill="none" ${dash ? 'stroke-dasharray="6 5"' : ''} ${arrow ? 'marker-end="url(#end)"' : ''}/>`,
    )
  }
  function zone(y, h, color, label) {
    out.push(
      `<rect x="22" y="${y}" width="676" height="${h}" rx="16" stroke="${colors[color]}" stroke-dasharray="6 4" fill="${fills[color]}"/>`,
    )
    text(360, y + 26, label, 15, color)
  }
  let height = 450
  const p = project[lang]
  switch (name) {
    case 'system': {
      const [client, app, ...deps] = p.system
      box(360, 58, 286, client, '', 3)
      line('M308 90V155')
      line('M414 155V90')
      text(225, 128, t('Demande', 'Request'))
      text(497, 128, t('Résultat', 'Result'))
      box(
        360,
        188,
        362,
        app,
        p.hero === 'MCP' ? 'Python · stdio' : 'Python · LangGraph',
      )
      line('M260 220V256H130V299')
      line('M360 220V299')
      line('M460 220V256H590V299')
      deps.forEach((label, i) => {
        const icon = label.split(' ')[0].toLowerCase()
        box(
          130 + 230 * i,
          332,
          209,
          label,
          '',
          [1, 2, 3][i],
          icons[icon] ? icon : '',
        )
      })
      text(
        360,
        409,
        t(
          'Services et adaptateurs selon la configuration',
          'Services and adapters depend on configuration',
        ),
        16,
      )
      break
    }
    case 'hexagon':
      height = 490
      zone(
        14,
        124,
        1,
        t('Adaptateurs et dépendances', 'Adapters and dependencies'),
      )
      zone(
        175,
        144,
        0,
        t('Interfaces de l’application', 'Application interfaces'),
      )
      p.ports.forEach(([port, impl, other], i) => {
        const x = 141 + i * 219
        box(x, 89, 206, impl, other, 3)
        line(`M${x} 121V174`, true)
        text(x, 244, port, 17, 0)
      })
      text(360, 292, p.core, 19)
      line('M360 319V360')
      zone(361, 106, 2, t('Domaine', 'Domain'))
      text(360, 432, p.domain, 19, 2)
      break
    case 'workflow':
      height = 440
      text(360, 34, p.flow, 20, 0)
      p.steps.forEach(([label], i) => {
        const y = 95 + 93 * i
        if (i === 3 && p.steps[1][0] === 'reason') {
          line('M605 281H671V188H606')
          line('M115 188H49V374H114')
        } else if (i)
          line(`M360 ${y - 61}V${y - 33}`, i === 3 && p.hero === 'Odoo')
        box(360, y, 490, '0' + (i + 1) + '    ' + label, '', i === 3 ? 2 : 3)
      })
      if (p.hero === 'Reflexion') {
        line('M605 281H674V188H606', true)
        text(660, 169, 'refetch', 15)
      }
      break
    case 'sequence': {
      const names = p.seq.slice(0, 3)
      names.forEach((label, i) => {
        const x = 122 + 238 * i
        box(x, 58, 212, label, '', i)
        line(`M${x} 90V422`, true, false)
      })
      ;[
        [0, 1],
        [1, 2],
        [2, 1],
        [1, 0],
      ].forEach(([a, b], i) => {
        const y = 154 + 76 * i
        text(122 + 119 * (a + b), y - 12, p.seq[i + 3], 17)
        line(`M${122 + 238 * a} ${y}H${122 + 238 * b}`, a > b)
      })
      break
    }
    case 'evaluation':
      ;[185, 535].forEach((x, i) => {
        text(x, 46, p.ev[i], 21, i)
        for (let k = 0; k < 3; k++) {
          const y = 118 + 127 * k
          box(x, y, 300, p.ev[2 + 3 * i + k], '', i)
          if (k < 2) line(`M${x} ${y + 32}v62`)
        }
      })
      break
    case 'security':
      height = 370
      zone(
        18,
        333,
        2,
        t(
          'Contrôles du parcours présenté',
          'Checks along the illustrated path',
        ),
      )
      p.security.forEach((item, i) => {
        const x = i === 0 || i === 3 ? 197 : 523,
          y = i < 2 ? 122 : 273
        box(x, y, 286, '0' + (i + 1) + '   ' + item, '', 3)
      })
      line('M340 122H379')
      line('M523 154V240')
      line('M380 273H341')
      break
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" width="720" height="${height}" viewBox="0 0 720 ${height}" font-family="Arial,sans-serif" text-anchor="middle"><defs><marker id="end" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#587199"/></marker></defs><rect width="720" height="${height}" fill="#f8faff"/>${out.join('')}</svg>`
}
