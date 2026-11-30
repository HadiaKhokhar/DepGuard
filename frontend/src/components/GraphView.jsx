import { useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'

// Cytoscape cannot read CSS variables, so grayscale values are chosen here.
function palette(dark) {
  return dark
    ? { ink: '#ffffff', soft: '#262626', mid: '#a3a3a3', line: '#737373' }
    : { ink: '#000000', soft: '#d4d4d4', mid: '#737373', line: '#a3a3a3' }
}

function buildStyle(c) {
  return [
    {
      selector: 'node',
      style: {
        'background-color': c.soft, 'border-width': 1.5, 'border-color': c.ink,
        label: 'data(label)', color: c.ink, 'font-size': 10, 'text-valign': 'bottom',
        'text-margin-y': 4, width: 14, height: 14, 'text-wrap': 'ellipsis',
        'text-max-width': 120, 'min-zoomed-font-size': 7,
      },
    },
    { selector: 'node[?direct]', style: { shape: 'round-rectangle', 'background-color': c.ink, width: 20, height: 20 } },
    { selector: 'node[kind = "root"]', style: { shape: 'diamond', 'background-color': c.ink, width: 32, height: 32, 'font-weight': 700 } },
    { selector: 'node[?dev]', style: { 'border-style': 'dashed' } },
    { selector: 'node[?vuln]', style: { shape: 'octagon', 'border-width': 4, 'border-style': 'double', width: 24, height: 24 } },
    {
      selector: 'edge',
      style: {
        width: 1, 'line-color': c.line, 'target-arrow-color': c.line, 'target-arrow-shape': 'triangle',
        'curve-style': 'bezier', 'arrow-scale': 0.7, opacity: 0.7,
      },
    },
    { selector: '.nolabel', style: { label: '' } },
    { selector: '.match', style: { 'border-width': 4, 'background-color': c.mid } },
    { selector: '.vuln', style: { shape: 'octagon', 'border-width': 4, 'border-style': 'double' } },
    { selector: '.dim', style: { opacity: 0.15 } },
    { selector: 'node.onpath', style: { 'border-width': 4, 'background-color': c.ink, opacity: 1 } },
    {
      selector: 'edge.onpath',
      style: { width: 3, 'line-color': c.ink, 'target-arrow-color': c.ink, opacity: 1, 'z-index': 10 },
    },
    { selector: 'node:selected', style: { 'border-width': 5, label: 'data(label)', 'overlay-opacity': 0 } },
    { selector: '.hidden', style: { display: 'none' } },
  ]
}

export default function GraphView({ graph, dark, filter, query, pathKeys, viewCommand, onSelect }) {
  const containerRef = useRef(null)
  const cyRef = useRef(null)
  const onSelectRef = useRef(onSelect)

  useEffect(() => {
    onSelectRef.current = onSelect
  })

  // 1. Create the Cytoscape instance from the backend's graph data.
  useEffect(() => {
    const elements = [
      ...graph.nodes.map((n) => ({
        data: {
          id: n.id, label: n.label, kind: n.kind, direct: n.is_direct, dev: n.scope === 'development', vuln: !!n.vulnerable ,
          db_id: n.db_id, depth: n.depth, name: n.name, version: n.version, scope: n.scope,
        }
      })),
      ...graph.edges.map((e) => ({ data: { id: `${e.source}->${e.target}`, source: e.source, target: e.target } })),
    ]
    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: buildStyle(palette(dark)),
      layout: { name: 'breadthfirst', directed: true, roots: ['PROJECT'], spacingFactor: 0.9, padding: 30 },
      wheelSensitivity: 0.25,
      minZoom: 0.05,
      maxZoom: 3,
    })
    if (graph.nodes.length > 60) {
      cy.nodes().filter((n) => !n.data('direct') && n.data('kind') !== 'root').addClass('nolabel')
    }
    cy.on('tap', 'node', (evt) => onSelectRef.current(evt.target.data()))
    cy.on('tap', (evt) => { if (evt.target === cy) onSelectRef.current(null) })
    cyRef.current = cy
    return () => {
      cy.destroy()
      cyRef.current = null
    }
  }, [graph, dark])

  // 2. Direct / transitive filter.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    cy.batch(() => {
      cy.nodes().forEach((n) => {
        const root = n.data('kind') === 'root'
        const direct = n.data('direct')
        const hide = !root && ((filter === 'direct' && !direct) || (filter === 'transitive' && direct))
        n.toggleClass('hidden', hide)
      })
    })
  }, [filter, graph, dark])

  // 3. Search: outline matches and zoom to them.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    cy.nodes().removeClass('match')
    const q = query.trim().toLowerCase()
    if (!q) return
    const matches = cy.nodes().filter((n) => String(n.data('label')).toLowerCase().includes(q))
    matches.addClass('match')
    if (matches.length) cy.animate({ fit: { eles: matches.slice(0, 20), padding: 80 }, duration: 250 })
  }, [query, graph, dark])

  // 4. Highlight the BFS shortest path from the root to the selected package.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    cy.elements().removeClass('onpath dim')
    if (!pathKeys || pathKeys.length < 2) return
    cy.elements().addClass('dim')
    pathKeys.forEach((key, i) => {
      cy.getElementById(key).removeClass('dim').addClass('onpath')
      if (i > 0) cy.getElementById(`${pathKeys[i - 1]}->${key}`).removeClass('dim').addClass('onpath')
    })
  }, [pathKeys, graph, dark])

  // 5. Zoom buttons.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy || viewCommand.id === 0) return
    if (viewCommand.type === 'fit') {
      cy.fit(undefined, 40)
      return
    }
    const factor = viewCommand.type === 'in' ? 1.3 : 1 / 1.3
    cy.zoom({ level: cy.zoom() * factor, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  }, [viewCommand])

  return <div ref={containerRef} className="h-full w-full" aria-label="Dependency graph" />
}
