export function initExplorer(copy, enlarge) {
  const container = document.querySelector('#explorer')
  const tabs = Array.from(container.querySelectorAll('[role=tab]'))
  const panels = Array.from(container.querySelectorAll('[role=tabpanel]'))
  const nodes = Array.from(container.querySelectorAll('.hotspot'))
  const zoom = document.querySelector('#zoom')
  function activate(index) {
    panels.forEach((p, i) => {
      p.hidden = i !== index
      tabs[i].setAttribute('aria-selected', String(i === index))
      tabs[i].tabIndex = i === index ? 0 : -1
    })
  }
  function select(index) {
    nodes.forEach((node, i) => {
      node.setAttribute('aria-pressed', String(i === index))
      document.getElementById('step-' + i).hidden = i !== index
    })
  }
  nodes.forEach((button, i) => (button.onclick = () => select(i)))
  function change(i) {
    activate(i)
    history.replaceState(null, '', '#' + panels[i].id)
  }
  tabs.forEach((tab, i) => {
    tab.onclick = () => change(i)
    tab.onkeydown = (e) => {
      const next = {
        Home: 0,
        End: tabs.length - 1,
        ArrowRight: (i + 1) % tabs.length,
        ArrowLeft: (i + tabs.length - 1) % tabs.length,
      }[e.key]
      if (next === undefined) return
      e.preventDefault()
      change(next)
      tabs[next].focus()
    }
    const panel = panels[i],
      img = panel.querySelector('img')
    img.onclick = () => enlarge(img)
    panel.querySelector('[data-zoom]').onclick = img.onclick
    panel.querySelector('[data-full]').onclick = async () => {
      enlarge(img)
      try {
        await document.documentElement.requestFullscreen?.()
      } catch {}
    }
    panel.querySelector('[data-copy]').onclick = () =>
      copy(new URL('#' + panel.id, location.href).href)
  })
  zoom.addEventListener('close', () => {
    if (document.fullscreenElement === document.documentElement)
      document.exitFullscreen()
  })
  function follow() {
    const idx = panels.findIndex((p) => '#' + p.id === location.hash)
    if (idx < 0) return
    activate(idx)
    container.scrollIntoView({ block: 'start' })
  }
  window.addEventListener('hashchange', follow)
  for (const link of document.querySelectorAll('a[href^="#arch-"]')) {
    link.addEventListener('click', (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return
      e.preventDefault()
      history.pushState(null, '', link.hash)
      follow()
    })
  }
  if (location.hash.startsWith('#read=')) {
    const [, , , view, step] = location.hash.slice(6).split(',')
    if (panels[+view]) activate(+view)
    if (nodes[+step]) select(+step)
  } else if (location.hash.startsWith('#arch-')) {
    activate(
      Math.max(
        0,
        panels.findIndex((p) => '#' + p.id === location.hash),
      ),
    )
    window.addEventListener('load', follow)
  }
  return () => [
    panels.findIndex((p) => !p.hidden),
    nodes.findIndex((n) => n.getAttribute('aria-pressed') === 'true'),
  ]
}
