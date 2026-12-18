import { initExplorer } from './explorer.js'
const $ = (s) => document.querySelector(s)
const all = (s) => Array.from(document.querySelectorAll(s))
const t = (fr, en) => (document.documentElement.lang === 'en' ? en : fr)
const make = (tag, text) =>
  Object.assign(document.createElement(tag), { textContent: text })
const headings = all('article :is(h2,h3)[id]')
const links = all('#toc a')
const titles = headings.map((h) => h.textContent)
const menu = $('#menu'),
  toc = $('#toc'),
  finder = $('#finder'),
  zoom = $('#zoom')
const minutes = Math.ceil(
  $('article').textContent.trim().split(/\s+/).length / 210,
)
$('#time').textContent = minutes + t(' min de lecture', ' min read')
$('#theme').onclick = () => {
  const root = document.documentElement
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'
  try {
    localStorage.theme = root.dataset.theme
  } catch {}
}
let timer
async function copy(value) {
  try {
    await navigator.clipboard.writeText(value)
    $('#status').textContent = t('Copié', 'Copied')
  } catch {
    prompt(t('Copier', 'Copy'), value)
  }
  clearTimeout(timer)
  timer = setTimeout(() => ($('#status').textContent = ''), 1800)
}
$('#copyLink').onclick = () => copy(location.href)
for (const h of headings) {
  const a = make('a', '#')
  a.href = '#' + h.id
  a.className = 'permalink'
  a.ariaLabel = t('Copier le lien vers ', 'Copy link to ') + h.textContent
  a.onclick = () => copy(a.href)
  h.append(a)
}
for (const pre of all('article pre')) {
  const path = pre.dataset.file || pre.parentElement.dataset.file
  const bar = make('div', path || 'Python')
  bar.className = 'codebar'
  const source = make('a', 'GitHub ↗')
  source.href =
    'https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/' +
    (path || 'tests/test_eval.py')
  const btn = make('button', t('Copier', 'Copy'))
  btn.onclick = () => copy(pre.textContent.trimEnd())
  bar.append(source, btn)
  pre.before(bar)
}
function enlarge(img) {
  const big = zoom.querySelector('img')
  big.className = ''
  big.src = img.src
  big.alt = img.alt
  big.onclick = () => big.classList.toggle('large')
  zoom.querySelector('p').textContent = img.alt
  zoom.showModal()
}
const viewState = initExplorer(copy, enlarge)
for (const img of all('article img:not(.drawing img)')) {
  const figure = make('figure', ''),
    btn = make('button', '')
  const parent = img.parentElement.tagName === 'P' ? img.parentElement : img
  parent.replaceWith(figure)
  btn.append(img)
  btn.ariaLabel = t('Agrandir ', 'Enlarge ') + img.alt
  figure.append(btn, make('figcaption', img.alt))
  btn.onclick = () => enlarge(img)
}
function expand(btn, on) {
  btn.setAttribute('aria-expanded', String(on))
  btn.parentElement.nextElementSibling.hidden = !on
}
for (const btn of all('.group button'))
  btn.onclick = () => expand(btn, btn.getAttribute('aria-expanded') !== 'true')
function toggle(on) {
  menu.setAttribute('aria-expanded', String(on))
  toc.classList.toggle('open', on)
  if (on)
    (toc.querySelector('[aria-current]') || links[0]).focus({
      preventScroll: true,
    })
}
menu.onclick = () => toggle(!toc.classList.contains('open'))
document.addEventListener('click', (e) => {
  if (
    !menu.contains(e.target) &&
    (!toc.contains(e.target) || e.target.closest('a'))
  )
    toggle(false)
  if (e.target instanceof HTMLDialogElement) e.target.close()
})
function reveal(h) {
  for (let d = h?.closest('details'); d; d = d.parentElement.closest('details'))
    d.open = true
}
function jump() {
  let h
  try {
    h = document.getElementById(decodeURIComponent(location.hash.slice(1)))
  } catch {
    return
  }
  if (h?.closest('details')) {
    reveal(h)
    h.scrollIntoView()
  }
}
window.addEventListener('hashchange', jump)
for (const a of links)
  a.onclick = () =>
    reveal(document.getElementById(decodeURIComponent(a.hash.slice(1))))
const fold = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const index = headings.map((h, i) => {
  const r = document.createRange()
  r.setStartBefore(h)
  r.setEndBefore(headings[i + 1] || $('.author'))
  return fold(r.toString())
})
function search() {
  const matches = $('#matches')
  matches.replaceChildren()
  const q = fold($('#query').value.trim())
  index.forEach((s, i) => {
    if (!s.includes(q)) return
    const a = make('a', titles[i])
    a.href = '#' + headings[i].id
    a.onclick = () => {
      finder.close()
      reveal(headings[i])
      if (q)
        for (const d of all('article details')) {
          if (
            headings[i].compareDocumentPosition(d) &
              Node.DOCUMENT_POSITION_FOLLOW &&
            (!headings[i + 1] ||
              d.compareDocumentPosition(headings[i + 1]) &
                Node.DOCUMENT_POSITION_FOLLOW) &&
            fold(d.textContent).includes(q)
          )
            d.open = true
        }
    }
    matches.append(a)
  })
  if (!matches.children.length)
    matches.textContent = t('Aucun résultat', 'No matches')
}
$('#search').onclick = () => {
  toggle(false)
  finder.showModal()
  search()
  $('#query').select()
}
$('#query').oninput = search
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && toc.classList.contains('open')) {
    toggle(false)
    menu.focus()
  }
  if (finder.open && e.target === $('#query') && e.key === 'Enter')
    $('#matches a')?.click()
  if (e.key === '/' && !e.ctrlKey && !e.metaKey && !$('dialog[open]')) {
    e.preventDefault()
    $('#search').click()
  }
})
let current = -2
function update() {
  const distance = document.documentElement.scrollHeight - innerHeight
  $('#progress').style.transform =
    'scaleX(' + Math.min(1, scrollY / Math.max(1, distance)) + ')'
  $('#floatTop').hidden = scrollY < 500
  const i = headings.findLastIndex(
    (h) => h.getClientRects().length && h.getBoundingClientRect().top <= 135,
  )
  if (i === current) return
  current = i
  links.forEach((a) => a.removeAttribute('aria-current'))
  const a = links[i]
  if (!a) return
  a.setAttribute('aria-current', 'location')
  const btn = a.closest('.group').querySelector('button')
  if (btn) expand(btn, true)
  const box = a.getBoundingClientRect(),
    nav = toc.getBoundingClientRect()
  if (box.bottom > nav.bottom || box.top < nav.top)
    toc.scrollTop += box.top - nav.top - nav.height / 3
}
window.addEventListener('scroll', update, { passive: true })
window.addEventListener('resize', update)
for (const d of all('details')) d.addEventListener('toggle', update)
for (const a of all('.languages a'))
  a.onclick = (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return
    e.preventDefault()
    const i = current
    const start =
      i < 0 ? 0 : headings[i].getBoundingClientRect().top + scrollY - 90
    const end = headings.slice(i + 1).find((h) => h.getClientRects().length)
    const fraction =
      (scrollY - start) /
      Math.max(
        1,
        (end
          ? end.getBoundingClientRect().top + scrollY - 90
          : document.documentElement.scrollHeight) - start,
      )
    const open = all('details')
      .map((d) => Number(d.open))
      .join('')
    location.assign(
      a.href +
        '#read=' +
        [i, fraction.toFixed(4), open, ...viewState()].join(','),
    )
  }
if (location.hash.startsWith('#read=')) {
  const [n, f, open] = location.hash.slice(6).split(',')
  const i = Number(n)
  all('details').forEach((d, k) => (d.open = open?.[k] === '1'))
  window.addEventListener('load', () => {
    const top = (h) => h.getBoundingClientRect().top + scrollY - 90
    const start = headings[i] ? top(headings[i]) : 0
    const next = headings.slice(i + 1).find((h) => h.getClientRects().length)
    const end = next ? top(next) : document.documentElement.scrollHeight
    history.replaceState(
      null,
      '',
      location.pathname + (headings[i] ? '#' + headings[i].id : ''),
    )
    window.scrollTo({
      top: start + Number(f) * (end - start),
      behavior: 'instant',
    })
    update()
  })
} else jump()
update()
