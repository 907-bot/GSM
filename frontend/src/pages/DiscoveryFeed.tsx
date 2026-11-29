import { useState, useEffect, useCallback } from 'react'
import {
  BookOpen,
  AlertTriangle,
  RefreshCw,
  ExternalLink,
  Loader2,
  Search,
  Filter,
  Calendar,
  User,
  Sparkles,
  Layers,
} from 'lucide-react'
import { api } from '../api'
import { LiveAgentProgress } from '../components/LiveAgentProgress'
import { TaskStatusPanel } from '../components/TaskStatusPanel'
import { useNavigate } from 'react-router-dom'
import { useSettingsStore } from '../store/settingsStore'

const SOURCE_TABS = [
  { id: 'all', label: 'All Sources', badgeColor: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/30' },
  { id: 'arxiv', label: 'arXiv Preprints', badgeColor: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30' },
  { id: 'huggingface', label: 'Hugging Face', badgeColor: 'bg-amber-500/20 text-amber-300 border-amber-500/30' },
  { id: 'pubmed', label: 'PubMed', badgeColor: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' },
  { id: 'openalex', label: 'OpenAlex', badgeColor: 'bg-purple-500/20 text-purple-300 border-purple-500/30' },
]

export function DiscoveryFeed() {
  const navigate = useNavigate()
  const { prefs } = useSettingsStore()

  const [selectedSource, setSelectedSource] = useState('all')
  const [searchQuery, setSearchQuery] = useState(prefs.discoveryDomain || '')
  const [activeQuery, setActiveQuery] = useState(prefs.discoveryDomain || '')
  const [page, setPage] = useState(1)

  const [papers, setPapers] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [fetchingMore, setFetchingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const limit = prefs.defaultPaperLimit || 25

  const loadPapers = useCallback(
    async (source: string, query: string, targetPage: number, forceRefresh: boolean) => {
      if (targetPage === 1) {
        setLoading(true)
      } else {
        setFetchingMore(true)
      }
      setError(null)

      try {
        const res = await api.fetchLatestPapers(query.trim(), limit, source, targetPage, forceRefresh)
        const incomingPapers = res.papers || []

        if (targetPage === 1) {
          setPapers(incomingPapers)
        } else {
          setPapers((prev) => {
            const seen = new Set(prev.map((p) => p.source_id || p.id || p.title))
            const fresh = incomingPapers.filter((p: any) => !seen.has(p.source_id || p.id || p.title))
            return [...prev, ...fresh]
          })
        }
      } catch (err: any) {
        setError(err.message || 'Failed to fetch papers from scholarly sources.')
      } finally {
        setLoading(false)
        setFetchingMore(false)
      }
    },
    [limit]
  )

  useEffect(() => {
    setPage(1)
    loadPapers(selectedSource, activeQuery, 1, false)
  }, [selectedSource, activeQuery, loadPapers])

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault()
    setActiveQuery(searchQuery)
    setPage(1)
  }

  function handleRefresh() {
    setPage(1)
    loadPapers(selectedSource, activeQuery, 1, true)
  }

  function handleFetchMore() {
    const nextPage = page + 1
    setPage(nextPage)
    loadPapers(selectedSource, activeQuery, nextPage, false)
  }

  function openExternalOrDetails(p: any) {
    const url = p.url || (p.doi ? `https://doi.org/${p.doi}` : '')
    if (url) {
      window.open(url, '_blank', 'noopener,noreferrer')
      return
    }
    navigate(`/papers?paper=${encodeURIComponent(p.id || p.source_id || '')}`)
  }

  const getSourceBadge = (source: string) => {
    const s = (source || '').toLowerCase()
    if (s.includes('arxiv')) {
      return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">arXiv</span>
    }
    if (s.includes('huggingface') || s.includes('hf')) {
      return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30">Hugging Face</span>
    }
    if (s.includes('pubmed')) {
      return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">PubMed</span>
    }
    if (s.includes('openalex')) {
      return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-500/20 text-purple-300 border border-purple-500/30">OpenAlex</span>
    }
    return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-slate-700/60 text-slate-300 border border-slate-600/40">{source || 'Scholarly'}</span>
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold gradient-text">Discovery Feed</h1>
          <p className="text-slate-400 mt-1">
            Real-time scientific preprints and published papers from arXiv, Hugging Face, PubMed, and OpenAlex.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleRefresh}
            disabled={loading || fetchingMore}
            className="glass-card px-4 py-2.5 flex items-center gap-2 text-sm font-medium text-slate-300 hover:text-white transition-all active:scale-95"
            title="Force refresh live papers from public academic APIs"
          >
            <RefreshCw className={`h-4 w-4 text-blue-400 ${loading ? 'animate-spin' : ''}`} />
            <span>{loading ? 'Refreshing...' : 'Refresh Feed'}</span>
          </button>
        </div>
      </div>

      {/* Search & Source Tabs Bar */}
      <div className="p-4 rounded-2xl glass-card space-y-4">
        <form onSubmit={handleSearchSubmit} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search across millions of papers (e.g. quantum algorithms, CRISPR prime editing, diffusion models)..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-900/80 border border-white/10 text-white placeholder-slate-500 text-sm focus:outline-none focus:border-blue-500"
            />
          </div>
          <button
            type="submit"
            className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm shadow flex items-center gap-1.5 transition-colors"
          >
            <Search className="h-4 w-4" />
            <span>Search</span>
          </button>
          {activeQuery && (
            <button
              type="button"
              onClick={() => {
                setSearchQuery('')
                setActiveQuery('')
                setPage(1)
              }}
              className="px-3 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 text-slate-400 text-sm transition-colors"
            >
              Clear
            </button>
          )}
        </form>

        {/* Source Pills */}
        <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-white/5">
          <div className="flex items-center gap-1.5 text-xs text-slate-400 mr-2 font-medium">
            <Filter className="h-3.5 w-3.5 text-blue-400" />
            <span>Source Filter:</span>
          </div>
          {SOURCE_TABS.map((tab) => {
            const isActive = selectedSource === tab.id
            return (
              <button
                key={tab.id}
                onClick={() => setSelectedSource(tab.id)}
                className={`px-3 py-1.5 text-xs font-medium rounded-lg border transition-all ${
                  isActive
                    ? 'bg-blue-600 text-white border-blue-500 shadow-md shadow-blue-500/20'
                    : 'border-white/10 text-slate-400 hover:text-white hover:border-white/20'
                }`}
              >
                {tab.label}
              </button>
            )
          })}
        </div>
      </div>

      {error && (
        <div className="glass-card p-4 border-rose-500/30 flex items-center gap-2 text-rose-400">
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <span className="text-sm">{error}</span>
        </div>
      )}

      <LiveAgentProgress />
      <TaskStatusPanel />

      {/* Loading Skeleton */}
      {loading && papers.length === 0 ? (
        <div className="space-y-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass-card p-6 animate-pulse space-y-3">
              <div className="flex gap-2">
                <div className="h-5 bg-slate-800 rounded w-20" />
                <div className="h-5 bg-slate-800 rounded w-28" />
              </div>
              <div className="h-6 bg-slate-800 rounded w-3/4" />
              <div className="h-4 bg-slate-800 rounded w-full" />
              <div className="h-4 bg-slate-800 rounded w-2/3" />
            </div>
          ))}
        </div>
      ) : papers.length === 0 ? (
        <div className="glass-card p-12 text-center space-y-3">
          <BookOpen className="h-10 w-10 text-slate-600 mx-auto" />
          <h3 className="text-lg font-semibold text-white">No papers found</h3>
          <p className="text-sm text-slate-400 max-w-md mx-auto">
            {activeQuery
              ? `No papers found matching "${activeQuery}". Try broader keywords or switch source filters.`
              : 'Click "Refresh Feed" or select another source to fetch preprints.'}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {papers.map((p, idx) => {
            const paperId = p.id || p.source_id || `paper-${idx}`
            const authorsList = Array.isArray(p.authors) ? p.authors.slice(0, 4).join(', ') : (p.authors || '')
            const pubDate = p.published_at ? String(p.published_at).slice(0, 10) : ''

            return (
              <div
                key={paperId}
                className="glass-card p-6 hover:border-blue-500/30 transition-all group space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {getSourceBadge(p.source)}
                    {p.source_id && (
                      <span className="text-[11px] font-mono text-slate-400 bg-slate-800/80 px-2 py-0.5 rounded border border-white/5">
                        {p.source_id}
                      </span>
                    )}
                  </div>

                  {pubDate && (
                    <div className="flex items-center gap-1 text-xs text-slate-400">
                      <Calendar className="h-3 w-3 text-slate-500" />
                      <span>{pubDate}</span>
                    </div>
                  )}
                </div>

                <div>
                  <h3
                    onClick={() => openExternalOrDetails(p)}
                    className="text-lg font-bold text-white group-hover:text-blue-300 transition-colors cursor-pointer leading-snug"
                  >
                    {p.title}
                  </h3>

                  {authorsList && (
                    <div className="flex items-center gap-1.5 text-xs text-slate-400 mt-1.5">
                      <User className="h-3 w-3 text-slate-500 shrink-0" />
                      <span className="truncate">{authorsList}</span>
                      {Array.isArray(p.authors) && p.authors.length > 4 && (
                        <span className="text-slate-500">et al.</span>
                      )}
                    </div>
                  )}
                </div>

                <p className="text-sm text-slate-300/90 leading-relaxed line-clamp-3">
                  {p.abstract || 'No abstract text available for this publication.'}
                </p>

                {/* Categories and Actions */}
                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/5">
                  <div className="flex flex-wrap gap-1.5 max-w-xl">
                    {(p.categories || []).slice(0, 5).map((cat: string, cIdx: number) => (
                      <span
                        key={cIdx}
                        className="text-[11px] px-2 py-0.5 rounded-full bg-slate-800/80 text-slate-400 border border-white/5"
                      >
                        {cat}
                      </span>
                    ))}
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => navigate(`/papers?paper=${encodeURIComponent(p.id || p.source_id || '')}`)}
                      className="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 text-xs font-medium transition-colors flex items-center gap-1"
                    >
                      <Sparkles className="h-3 w-3 text-blue-400" />
                      <span>Analyze</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => openExternalOrDetails(p)}
                      className="px-3 py-1.5 rounded-lg bg-blue-600/30 hover:bg-blue-600/50 text-blue-200 text-xs font-semibold border border-blue-500/30 transition-colors flex items-center gap-1"
                    >
                      <span>Open Source</span>
                      <ExternalLink className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              </div>
            )
          })}

          {/* Fetch More Button */}
          <div className="pt-4 flex justify-center">
            <button
              onClick={handleFetchMore}
              disabled={fetchingMore || loading}
              className="px-6 py-3 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-semibold text-sm shadow-lg shadow-blue-500/20 active:scale-95 transition-all flex items-center gap-2 disabled:opacity-50"
            >
              {fetchingMore ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Fetching Next Page from {selectedSource.toUpperCase()}...</span>
                </>
              ) : (
                <>
                  <Layers className="h-4 w-4" />
                  <span>Fetch More Real Papers (Page {page + 1})</span>
                </>
              )}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
