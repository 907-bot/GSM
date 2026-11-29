import { useState, useEffect, useCallback, useRef } from 'react'
import {
  Network,
  Search,
  RotateCw,
  AlertTriangle,
  Loader2,
  ZoomIn,
  ZoomOut,
  Maximize2,
  MessageSquare,
  Sparkles,
  Info,
  X,
} from 'lucide-react'
import * as d3 from 'd3-force'
import { api } from '../api'
import { useNavigate } from 'react-router-dom'

const MAJOR_GROUPS: Record<string, { color: string; glow: string; label: string; subcategories: string[] }> = {
  ai_ml: {
    color: '#6366f1',
    glow: 'rgba(99, 102, 241, 0.4)',
    label: 'AI & Machine Learning',
    subcategories: ['transformers', 'diffusion_models', 'reinforcement_learning', 'graph_neural_networks', 'computer_vision', 'nlp'],
  },
  quantum: {
    color: '#06b6d4',
    glow: 'rgba(6, 182, 212, 0.4)',
    label: 'Quantum Computing',
    subcategories: ['qubits', 'entanglement', 'error_mitigation', 'quantum_algorithms', 'superconducting_circuits', 'quantum_annealing'],
  },
  biomedicine: {
    color: '#10b981',
    glow: 'rgba(16, 185, 129, 0.4)',
    label: 'Biomedicine & Genomics',
    subcategories: ['crispr_cas', 'oncology', 'protein_folding', 'drug_discovery', 'immunotherapy', 'cell_biology'],
  },
  physics: {
    color: '#f59e0b',
    glow: 'rgba(245, 158, 11, 0.4)',
    label: 'Physics & Materials',
    subcategories: ['condensed_matter', 'superconductivity', 'nanomaterials', 'topological_insulators', 'astrophysics', 'thermodynamics'],
  },
  interdisciplinary: {
    color: '#a855f7',
    glow: 'rgba(168, 85, 247, 0.4)',
    label: 'Cross-Domain Horizons',
    subcategories: ['neuromorphic_computing', 'quantum_biology', 'synthetic_biology', 'bioinformatics'],
  },
}

type GraphNode = {
  id: string
  label: string
  group: string
  val: number
  isMajor?: boolean
  papersCount?: number
  samplePapers?: string[]
  x?: number
  y?: number
  vx?: number
  vy?: number
}

type GraphLink = {
  source: string | any
  target: string | any
  label?: string
  strength?: number
}

type GraphData = {
  nodes: GraphNode[]
  links: GraphLink[]
}

export function GraphExplorer() {
  const navigate = useNavigate()
  const [searchQuery, setSearchQuery] = useState('')
  const [graphData, setGraphData] = useState<GraphData | null>(null)
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingPapers, setLoadingPapers] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [filterDomain, setFilterDomain] = useState('all')

  const [zoomLevel, setZoomLevel] = useState(1)
  const simRef = useRef<d3.Simulation<any, any> | null>(null)
  const svgRef = useRef<SVGSVGElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  // Build semantic graph from episodic memory and live preprints
  const buildGraph = useCallback(async (topic = '') => {
    setLoadingPapers(true)
    setError(null)

    try {
      let papers: any[] = []
      if (topic.trim()) {
        const fetched = await api.fetchLatestPapers(topic.trim(), 40, 'all', 1, true)
        papers = fetched.papers || []
      } else {
        const memory = await api.listPapers(1, 100)
        papers = memory.data || []
        if (papers.length < 10) {
          const fetched = await api.fetchLatestPapers('', 40, 'all', 1, false)
          papers = fetched.papers || []
        }
      }

      // Group papers into concepts
      const nodesMap = new Map<string, GraphNode>()
      const linksList: GraphLink[] = []

      // 1. Add Major domain nodes
      Object.entries(MAJOR_GROUPS).forEach(([key, info]) => {
        nodesMap.set(key, {
          id: key,
          label: info.label,
          group: key,
          val: 28,
          isMajor: true,
          papersCount: 0,
          samplePapers: [],
        })
      })

      // 2. Classify retrieved papers and extract concept sub-nodes
      papers.forEach((p) => {
        const payload = p.payload || p
        const title = payload.title || 'Untitled paper'
        const cats = (payload.categories || []).map((c: string) => String(c).toLowerCase())
        const text = `${title} ${payload.abstract || ''}`.toLowerCase()

        let matchedDomain = 'interdisciplinary'
        if (text.includes('quantum') || text.includes('qubit') || cats.some((c: string) => c.includes('quant'))) {
          matchedDomain = 'quantum'
        } else if (text.includes('learning') || text.includes('neural') || text.includes('transformer') || cats.some((c: string) => c.includes('cs.'))) {
          matchedDomain = 'ai_ml'
        } else if (text.includes('cancer') || text.includes('protein') || text.includes('drug') || text.includes('crispr') || cats.some((c: string) => c.includes('bio') || c.includes('med'))) {
          matchedDomain = 'biomedicine'
        } else if (text.includes('crystal') || text.includes('physics') || text.includes('superconduct') || cats.some((c: string) => c.includes('physics') || c.includes('cond-mat'))) {
          matchedDomain = 'physics'
        }

        // Increment domain paper count
        const domNode = nodesMap.get(matchedDomain)
        if (domNode) {
          domNode.papersCount = (domNode.papersCount || 0) + 1
          if (domNode.samplePapers && domNode.samplePapers.length < 5) {
            domNode.samplePapers.push(title)
          }
        }

        // Extract sub-concept from categories or keywords
        const subConcept = cats[0] || (payload.source_id ? `paper:${payload.source_id}` : title.slice(0, 25))
        const subId = `concept:${subConcept}`

        if (!nodesMap.has(subId)) {
          nodesMap.set(subId, {
            id: subId,
            label: subConcept,
            group: matchedDomain,
            val: 12,
            isMajor: false,
            papersCount: 1,
            samplePapers: [title],
          })
          linksList.push({
            source: matchedDomain,
            target: subId,
            label: 'categorizes',
            strength: 1,
          })
        } else {
          const existing = nodesMap.get(subId)!
          existing.papersCount = (existing.papersCount || 1) + 1
          existing.val = Math.min(22, existing.val + 2)
          if (existing.samplePapers && existing.samplePapers.length < 4) {
            existing.samplePapers.push(title)
          }
        }
      })

      // Add cross-domain links
      const majorKeys = Object.keys(MAJOR_GROUPS)
      for (let i = 0; i < majorKeys.length; i++) {
        for (let j = i + 1; j < majorKeys.length; j++) {
          linksList.push({
            source: majorKeys[i],
            target: majorKeys[j],
            label: 'cross_disciplinary',
            strength: 0.3,
          })
        }
      }

      setGraphData({
        nodes: Array.from(nodesMap.values()),
        links: linksList,
      })
    } catch (err: any) {
      setError(err.message || 'Failed to construct graph.')
    } finally {
      setLoading(false)
      setLoadingPapers(false)
    }
  }, [])

  useEffect(() => {
    buildGraph()
  }, [buildGraph])

  // Simulation Render
  const runSimulation = useCallback((data: GraphData) => {
    if (!svgRef.current || !data || !data.nodes.length) return
    const svg = svgRef.current
    const width = svg.clientWidth || 900
    const height = 540

    if (simRef.current) simRef.current.stop()

    let linksG = svg.querySelector('.links-layer') as SVGGElement
    let nodesG = svg.querySelector('.nodes-layer') as SVGGElement

    if (!linksG) {
      linksG = document.createElementNS('http://www.w3.org/2000/svg', 'g')
      linksG.setAttribute('class', 'links-layer')
      svg.appendChild(linksG)
    }
    if (!nodesG) {
      nodesG = document.createElementNS('http://www.w3.org/2000/svg', 'g')
      nodesG.setAttribute('class', 'nodes-layer')
      svg.appendChild(nodesG)
    }

    linksG.innerHTML = ''
    nodesG.innerHTML = ''

    const nodeElements = new Map<string, { g: SVGGElement; circle: SVGCircleElement; text: SVGTextElement }>()

    // Render links
    data.links.forEach((l) => {
      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line')
      const isCross = l.label === 'cross_disciplinary'
      line.setAttribute('stroke', isCross ? 'rgba(148, 163, 184, 0.2)' : 'rgba(99, 102, 241, 0.35)')
      line.setAttribute('stroke-width', isCross ? '1' : '1.5')
      if (isCross) {
        line.setAttribute('stroke-dasharray', '4,4')
      }
      linksG.appendChild(line)
    })

    // Render nodes
    data.nodes.forEach((n) => {
      const g = document.createElementNS('http://www.w3.org/2000/svg', 'g')
      g.setAttribute('class', 'cursor-pointer transition-transform duration-150')

      const groupCfg = MAJOR_GROUPS[n.group] || MAJOR_GROUPS.interdisciplinary
      const color = groupCfg.color
      const radius = n.isMajor ? 24 : Math.max(7, n.val)
      const matchesFilter = filterDomain === 'all' || n.group === filterDomain

      // Outer glow circle
      if (n.isMajor && matchesFilter) {
        const halo = document.createElementNS('http://www.w3.org/2000/svg', 'circle')
        halo.setAttribute('r', String(radius + 6))
        halo.setAttribute('fill', groupCfg.glow)
        halo.setAttribute('class', 'animate-pulse')
        g.appendChild(halo)
      }

      const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle')
      circle.setAttribute('r', String(radius))
      circle.setAttribute('fill', color)
      circle.setAttribute('fill-opacity', matchesFilter ? (n.isMajor ? '0.95' : '0.8') : '0.15')
      circle.setAttribute('stroke', '#ffffff')
      circle.setAttribute('stroke-width', n.isMajor ? '2.5' : '1')
      circle.setAttribute('stroke-opacity', matchesFilter ? '1' : '0.2')
      g.appendChild(circle)

      const text = document.createElementNS('http://www.w3.org/2000/svg', 'text')
      text.setAttribute('dy', String(radius + 15))
      text.setAttribute('text-anchor', 'middle')
      text.setAttribute('fill', n.isMajor ? '#ffffff' : '#cbd5e1')
      text.setAttribute('fill-opacity', matchesFilter ? '1' : '0.2')
      text.setAttribute('font-size', n.isMajor ? '12px' : '9px')
      text.setAttribute('font-weight', n.isMajor ? 'bold' : '500')
      text.textContent = n.label.length > 22 ? `${n.label.slice(0, 20)}...` : n.label
      g.appendChild(text)

      // Click handler
      g.addEventListener('click', () => {
        setSelectedNode(n)
      })

      nodesG.appendChild(g)
      nodeElements.set(n.id, { g, circle, text })
    })

    const simNodes = data.nodes.map((n) => ({ ...n }))
    const simLinks = data.links.map((l) => ({ source: l.source, target: l.target }))

    const simulation = d3
      .forceSimulation(simNodes)
      .force(
        'link',
        d3
          .forceLink(simLinks)
          .id((d: any) => d.id)
          .distance((d: any) => (d.source?.isMajor && d.target?.isMajor ? 220 : 90))
      )
      .force('charge', d3.forceManyBody().strength((d: any) => (d.isMajor ? -500 : -160)))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide().radius((d: any) => (d.isMajor ? 35 : 18)))
      .alphaDecay(0.025)

    const lineElements = linksG.querySelectorAll('line')

    simulation.on('tick', () => {
      lineElements.forEach((line, i) => {
        const l = simLinks[i]
        if (!l) return
        const s = l.source as any
        const t = l.target as any
        if (s.x != null && s.y != null && t.x != null && t.y != null) {
          line.setAttribute('x1', s.x)
          line.setAttribute('y1', s.y)
          line.setAttribute('x2', t.x)
          line.setAttribute('y2', t.y)
        }
      })
      simNodes.forEach((d: any) => {
        const el = nodeElements.get(d.id)
        if (el && d.x != null && d.y != null) {
          el.g.setAttribute('transform', `translate(${d.x},${d.y})`)
        }
      })
    })

    simRef.current = simulation
  }, [filterDomain])

  useEffect(() => {
    if (graphData && graphData.nodes.length > 0) {
      runSimulation(graphData)
    }
  }, [graphData, filterDomain, runSimulation])

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!searchQuery.trim()) return
    buildGraph(searchQuery.trim())
  }

  const zoomIn = () => setZoomLevel((z) => Math.min(2.0, z + 0.15))
  const zoomOut = () => setZoomLevel((z) => Math.max(0.5, z - 0.15))
  const resetZoom = () => {
    setZoomLevel(1)
    if (simRef.current) simRef.current.alpha(0.3).restart()
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold gradient-text">Semantic Graph Explorer</h1>
          <p className="text-slate-400 mt-1">
            Interactive multi-domain scientific ontology linking papers, concepts, and breakthroughs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => buildGraph()}
            disabled={loadingPapers}
            className="glass-card px-4 py-2 flex items-center gap-2 text-xs font-semibold text-blue-300 hover:text-white transition-colors disabled:opacity-50"
          >
            {loadingPapers ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCw className="h-3.5 w-3.5" />}
            Rebuild Knowledge Graph
          </button>
        </div>
      </div>

      {/* Search & Domain Filter Bar */}
      <div className="p-4 rounded-2xl glass-card space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Query concept or frontier (e.g. quantum annealer, CRISPR base editing, diffusion models)..."
              className="w-full pl-10 pr-4 py-2 rounded-xl bg-slate-900/80 border border-white/10 text-white placeholder-slate-500 text-sm focus:outline-none focus:border-blue-500"
            />
          </div>
          <button
            type="submit"
            className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold transition-colors flex items-center gap-1.5"
          >
            <Sparkles className="h-4 w-4" />
            <span>Explore Concept</span>
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-white/5">
          <span className="text-xs font-semibold text-slate-400 mr-1">Focus Domain:</span>
          <button
            onClick={() => setFilterDomain('all')}
            className={`px-3 py-1 rounded-lg text-xs font-medium border transition-colors ${
              filterDomain === 'all'
                ? 'bg-blue-600 text-white border-blue-500 shadow'
                : 'border-white/10 text-slate-400 hover:text-white'
            }`}
          >
            All Disciplines
          </button>
          {Object.entries(MAJOR_GROUPS).map(([key, info]) => (
            <button
              key={key}
              onClick={() => setFilterDomain(key)}
              className={`px-3 py-1 rounded-lg text-xs font-medium border transition-colors flex items-center gap-1.5 ${
                filterDomain === key
                  ? 'bg-blue-600 text-white border-blue-500 shadow'
                  : 'border-white/10 text-slate-400 hover:text-white'
              }`}
            >
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: info.color }} />
              <span>{info.label}</span>
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="glass-card p-4 border-rose-500/30 flex items-center gap-2 text-rose-400 text-sm">
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Graph Canvas & Inspector Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Canvas Area */}
        <div className="lg:col-span-3 glass-card p-4 relative overflow-hidden flex flex-col">
          <div
            ref={containerRef}
            className="w-full h-[540px] bg-slate-950/70 rounded-2xl border border-white/5 relative overflow-hidden"
          >
            {loading ? (
              <div className="h-full flex flex-col items-center justify-center space-y-3">
                <Network className="h-12 w-12 text-blue-400 animate-pulse" />
                <p className="text-sm text-slate-400">Synthesizing multi-domain semantic graph...</p>
              </div>
            ) : (
              <div
                style={{
                  transform: `scale(${zoomLevel})`,
                  transformOrigin: 'center center',
                  transition: 'transform 0.15s ease-out',
                  width: '100%',
                  height: '100%',
                }}
              >
                <svg ref={svgRef} width="100%" height="100%" className="w-full h-full select-none" />
              </div>
            )}

            {/* Canvas Zoom & Legend Controls */}
            <div className="absolute top-4 right-4 flex items-center gap-1.5 bg-slate-900/90 p-1.5 rounded-xl border border-white/10 shadow-lg backdrop-blur">
              <button
                type="button"
                onClick={zoomIn}
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
                title="Zoom in"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={zoomOut}
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
                title="Zoom out"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={resetZoom}
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
                title="Reset zoom"
              >
                <Maximize2 className="h-4 w-4" />
              </button>
            </div>

            {/* Floating Domain Legend */}
            <div className="absolute bottom-4 left-4 glass-card p-3 text-xs space-y-1.5 max-w-xs backdrop-blur-md">
              <span className="text-[10px] uppercase font-bold text-slate-500 tracking-wider block mb-1">
                Ontology Legend
              </span>
              {Object.entries(MAJOR_GROUPS).map(([k, info]) => (
                <div key={k} className="flex items-center gap-2 text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: info.color }} />
                  <span className="truncate">{info.label}</span>
                </div>
              ))}
              <div className="pt-1.5 border-t border-white/5 text-[11px] text-slate-400">
                <span>Click any node to inspect papers & relationships.</span>
              </div>
            </div>
          </div>
        </div>

        {/* Inspector Panel */}
        <div className="glass-card p-5 space-y-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <Info className="h-4 w-4 text-blue-400" />
                <h3 className="font-bold text-white text-sm">Node Inspector</h3>
              </div>
              {selectedNode && (
                <button
                  type="button"
                  onClick={() => setSelectedNode(null)}
                  className="p-1 rounded text-slate-400 hover:text-white"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>

            {selectedNode ? (
              <div className="mt-4 space-y-4">
                <div>
                  <span
                    className="inline-block text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded border mb-1.5"
                    style={{
                      borderColor: MAJOR_GROUPS[selectedNode.group]?.color,
                      color: MAJOR_GROUPS[selectedNode.group]?.color,
                    }}
                  >
                    {MAJOR_GROUPS[selectedNode.group]?.label || selectedNode.group}
                  </span>
                  <h4 className="text-lg font-extrabold text-white leading-snug">{selectedNode.label}</h4>
                  <p className="text-xs text-slate-400 mt-1">
                    Grounded in <strong className="text-white">{selectedNode.papersCount || 1}</strong> related publications.
                  </p>
                </div>

                {/* Sample Papers List */}
                {selectedNode.samplePapers && selectedNode.samplePapers.length > 0 && (
                  <div className="space-y-2">
                    <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
                      Associated Literature:
                    </span>
                    <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
                      {selectedNode.samplePapers.map((paperTitle, idx) => (
                        <div
                          key={idx}
                          className="p-2 rounded-xl bg-slate-900/80 border border-white/5 text-xs text-slate-300 hover:text-white transition-colors"
                        >
                          <p className="line-clamp-2">{paperTitle}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="py-16 text-center space-y-2">
                <Network className="h-8 w-8 text-slate-600 mx-auto" />
                <p className="text-sm font-medium text-slate-400">Select any node on the graph</p>
                <p className="text-xs text-slate-500 max-w-xs mx-auto">
                  Click a domain hub or concept leaf to examine connected research papers and explore hypotheses.
                </p>
              </div>
            )}
          </div>

          {/* Action Buttons for selected node */}
          {selectedNode && (
            <div className="space-y-2 pt-4 border-t border-white/10">
              <button
                type="button"
                onClick={() => navigate(`/research-chat`)}
                className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs transition-colors flex items-center justify-center gap-1.5 shadow"
              >
                <MessageSquare className="h-3.5 w-3.5" />
                <span>Chat with AI on this topic</span>
              </button>
              <button
                type="button"
                onClick={() => navigate(`/bottlenecks`)}
                className="w-full py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 font-medium text-xs transition-colors flex items-center justify-center gap-1.5"
              >
                <Sparkles className="h-3.5 w-3.5 text-amber-400" />
                <span>Check Bottlenecks</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
