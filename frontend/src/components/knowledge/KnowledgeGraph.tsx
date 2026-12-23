import { useEffect, useMemo, useState } from 'react'
import {
  Brain,
  BookOpen,
  Bookmark,
  FileText,
  Network,
  RefreshCw,
  Search,
  StickyNote,
  X,
  ChevronRight,
  Sparkles,
  Lightbulb,
} from 'lucide-react'

import { knowledgeApi } from '../../services/knowledgeApi'
import './KnowledgeGraph.css'

interface SourceReference {
  annotation_id?: string
  book_id?: string
  page_number?: number | null
  annotation_type?: string
  content?: string
  book_title?: string
}

interface GraphNode {
  id: string
  type: 'annotation' | 'topic' | 'concept'
  annotation_type?: 'highlight' | 'note' | 'bookmark'
  content?: string
  label?: string
  name?: string
  description?: string
  page_number?: number | null
  book_id?: string
  book_title?: string
  book_ids?: string[]
  topics?: string[]
  annotation_count?: number
  source_references?: SourceReference[]
  cross_book?: boolean
}

interface GraphEdge {
  id?: string
  source: string
  target: string
  relationship: string
  relationship_type?: string
  shared_topic?: string
  cross_book?: boolean
  explanation?: string
  confidence?: number
  detection_method?: string
}

interface GraphData {
  user_id: string
  total_annotations: number
  total_topics: number
  total_concepts?: number
  total_semantic_relationships?: number
  total_connections: number
  cross_book_connections: number
  nodes: GraphNode[]
  edges: GraphEdge[]
}

interface GraphResponse {
  agent: string
  action: string
  result: GraphData
  status: string
}

type ViewFilter = 'all' | 'topics' | 'annotations' | 'concepts' | 'cross-book'

function KnowledgeGraph() {
  const [graph, setGraph] = useState<GraphData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [filter, setFilter] = useState<ViewFilter>('all')
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null)

  const loadGraph = async () => {
    setLoading(true)
    setError('')
    setSelectedNode(null)

    try {
      const response = await knowledgeApi.getGraph() as GraphResponse
      if (!response?.result) {
        throw new Error('The graph API returned no graph data.')
      }
      setGraph(response.result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load your learning map.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadGraph()
  }, [])

  const visualNodes = useMemo(() => {
    if (!graph) return []

    const centerX = 460
    const centerY = 380
    const ringByType: Record<GraphNode['type'], number> = {
      topic: 112,
      concept: 224,
      annotation: 336,
    }
    const typeOrder: GraphNode['type'][] = ['topic', 'concept', 'annotation']

    return typeOrder.flatMap(type => {
      const items = graph.nodes.filter(node => node.type === type)
      const ring = ringByType[type]
      return items.map((node, index) => {
        const angle = (-Math.PI / 2) + (2 * Math.PI * index / Math.max(items.length, 1))
        return {
          node,
          x: centerX + Math.cos(angle) * ring,
          y: centerY + Math.sin(angle) * ring,
          angle,
        }
      })
    })
  }, [graph])

  const visualNodeMap = useMemo(
    () => new Map(visualNodes.map(item => [item.node.id, item] as const)),
    [visualNodes]
  )

  const visibleVisualNodes = useMemo(() => {
    const term = searchTerm.trim().toLowerCase()
    return visualNodes.filter(({ node }) => {
      const label = getGraphNodeTitle(node)
      const matchesSearch = !term ||
        `${label} ${node.description || ''}`.toLowerCase().includes(term)
      const matchesFilter = filter === 'all' ||
        (filter === 'topics' && node.type === 'topic') ||
        (filter === 'concepts' && node.type === 'concept') ||
        (filter === 'annotations' && node.type === 'annotation') ||
        (filter === 'cross-book' && (
          node.cross_book ||
          graph?.edges.some(edge =>
            edge.cross_book && (edge.source === node.id || edge.target === node.id)
          )
        ))
      return matchesSearch && matchesFilter
    })
  }, [visualNodes, searchTerm, filter, graph])

  const visibleVisualIds = useMemo(
    () => new Set(visibleVisualNodes.map(item => item.node.id)),
    [visibleVisualNodes]
  )

  const selectedNeighbourIds = useMemo(() => {
    if (!selectedNode || !graph) return new Set<string>()
    const ids = new Set<string>([selectedNode.id])
    graph.edges.forEach(edge => {
      if (edge.source === selectedNode.id) ids.add(edge.target)
      if (edge.target === selectedNode.id) ids.add(edge.source)
    })
    return ids
  }, [selectedNode, graph])

  const selectedRelatedNodes = useMemo(() => {
    if (!selectedNode || !graph) return []
    const relatedIds = new Set<string>()
    graph.edges.forEach(edge => {
      if (edge.source === selectedNode.id) relatedIds.add(edge.target)
      if (edge.target === selectedNode.id) relatedIds.add(edge.source)
    })
    return graph.nodes.filter(node => relatedIds.has(node.id)).slice(0, 8)
  }, [selectedNode, graph])

  function getAnnotationIcon(type?: string) {
    switch (type) {
      case 'highlight':
        return <FileText size={17} />
      case 'note':
        return <StickyNote size={17} />
      case 'bookmark':
        return <Bookmark size={17} />
      default:
        return <FileText size={17} />
    }
  }

  function getAnnotationLabel(node: GraphNode) {
    const content = node.content || 'Saved learning material'
    return content.length > 145 ? `${content.slice(0, 145)}...` : content
  }

  function getTopicLabel(node: GraphNode) {
    return node.label || 'Untitled topic'
  }

  function getConceptLabel(node: GraphNode) {
    return node.name || node.label || 'Untitled concept'
  }

  function getGraphNodeTitle(node: GraphNode) {
    if (node.type === 'topic') return getTopicLabel(node)
    if (node.type === 'concept') return getConceptLabel(node)
    return getAnnotationLabel(node)
  }

  if (loading) {
    return (
      <div className="learning-state">
        <RefreshCw className="spinning" size={28} />
        <h3>Organising your learning map...</h3>
        <p>Connecting your saved ideas, concepts and topics.</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="learning-state learning-error">
        <Network size={32} />
        <h3>Unable to load your learning map</h3>
        <p>{error}</p>
        <button className="learning-primary-button" onClick={loadGraph}>Try again</button>
      </div>
    )
  }

  if (!graph) return null

  return (
    <div className="learning-page learning-page-graph-only">
      <header className="learning-header">
        <div>
          <span className="learning-eyebrow">
            <Sparkles size={15} />
            YOUR PERSONAL INTELLIGENCE
          </span>
          <h1>My Learning Map</h1>
          <p>Explore your saved ideas and see how your knowledge connects.</p>
        </div>
        <button className="learning-refresh" onClick={loadGraph} disabled={loading}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </header>

      <section className="learning-workspace learning-graph-workspace">
        <div className="learning-section-heading">
          <div>
            <h2>Explore your knowledge network</h2>
            <p>Select a node to highlight its connections and explore related ideas.</p>
          </div>
        </div>

        <div className="learning-toolbar">
          <div className="learning-search">
            <Search size={18} />
            <input
              value={searchTerm}
              onChange={event => setSearchTerm(event.target.value)}
              placeholder="Search topics, concepts or saved ideas..."
            />
            {searchTerm && (
              <button onClick={() => setSearchTerm('')} aria-label="Clear search">
                <X size={16} />
              </button>
            )}
          </div>

          <div className="learning-filters">
            {([
              ['all', 'Everything'],
              ['topics', 'Topics'],
              ['annotations', 'Saved ideas'],
              ['concepts', 'Concepts'],
              ['cross-book', 'Cross-book'],
            ] as [ViewFilter, string][]).map(([value, label]) => (
              <button
                key={value}
                className={filter === value ? 'active' : ''}
                onClick={() => {
                  setFilter(value)
                  setSelectedNode(null)
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <section className="learning-visual-section" aria-label="Interactive knowledge network">
          <div className="learning-visual-heading">
            <div>
              <span className="learning-visual-kicker"><Network size={15} /> KNOWLEDGE NETWORK</span>
              <h2>See how your learning connects</h2>
              <p>Choose any node to highlight its direct connections.</p>
            </div>
            <div className="learning-visual-count">
              {visibleVisualNodes.length} nodes <span>·</span>{' '}
              {graph.edges.filter(edge =>
                visibleVisualIds.has(edge.source) && visibleVisualIds.has(edge.target)
              ).length} links
            </div>
          </div>

          <div className="learning-graph-legend">
            <span><i className="topic-dot" /> Topics</span>
            <span><i className="concept-dot" /> Concepts</span>
            <span><i className="idea-dot" /> Saved ideas</span>
            <span><i className="cross-dot" /> Cross-book link</span>
          </div>

          {visibleVisualNodes.length ? (
            <div className="learning-graph-canvas">
              <div className="learning-radial-canvas">
                <svg
                  viewBox="0 0 920 760"
                  role="img"
                  aria-label="Interactive learning map showing topics, concepts and saved ideas connected around your learning hub"
                >
                  <defs>
                    <linearGradient id="learning-edge-gradient" x1="0" y1="0" x2="1" y2="1">
                      <stop offset="0%" stopColor="#c18be9" />
                      <stop offset="100%" stopColor="#8298e8" />
                    </linearGradient>
                  </defs>

                  <circle className="learning-ring learning-ring-topics" cx="460" cy="380" r="112" />
                  <circle className="learning-ring learning-ring-concepts" cx="460" cy="380" r="224" />
                  <circle className="learning-ring learning-ring-ideas" cx="460" cy="380" r="336" />

                  {graph.edges.map((edge, index) => {
                    const source = visualNodeMap.get(edge.source)
                    const target = visualNodeMap.get(edge.target)
                    if (!source || !target ||
                      !visibleVisualIds.has(edge.source) ||
                      !visibleVisualIds.has(edge.target)
                    ) return null

                    const active = selectedNeighbourIds.has(edge.source) &&
                      selectedNeighbourIds.has(edge.target)

                    return (
                      <line
                        key={edge.id || `${edge.source}-${edge.target}-${index}`}
                        x1={source.x}
                        y1={source.y}
                        x2={target.x}
                        y2={target.y}
                        className={`learning-graph-edge ${edge.cross_book ? 'cross-book' : ''} ${selectedNode ? (active ? 'is-active' : 'is-muted') : ''}`}
                      />
                    )
                  })}

                  <g className="learning-radial-hub">
                    <circle cx="460" cy="380" r="52" />
                    <text x="460" y="375" textAnchor="middle">YOUR</text>
                    <text x="460" y="393" textAnchor="middle">LEARNING</text>
                  </g>

                  {visibleVisualNodes.map(({ node, x, y, angle }) => {
                    const isSelected = selectedNode?.id === node.id
                    const isConnected = !selectedNode || selectedNeighbourIds.has(node.id)
                    const title = getGraphNodeTitle(node)
                    const shortTitle = title.length > 17 ? `${title.slice(0, 16)}…` : title
                    const labelX = x + Math.cos(angle) * 34
                    const labelY = y + Math.sin(angle) * 34
                    const anchor = Math.cos(angle) > 0.28
                      ? 'start'
                      : Math.cos(angle) < -0.28 ? 'end' : 'middle'

                    return (
                      <g
                        key={node.id}
                        className={`learning-graph-node ${node.type} ${isSelected ? 'is-selected' : ''} ${!isConnected ? 'is-muted' : ''}`}
                        role="button"
                        tabIndex={0}
                        aria-label={`Open ${node.type}: ${title}`}
                        onClick={() => setSelectedNode(node)}
                        onKeyDown={event => {
                          if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault()
                            setSelectedNode(node)
                          }
                        }}
                      >
                        <circle className="learning-node-halo" cx={x} cy={y} r={node.type === 'topic' ? 25 : 21} />
                        <circle className="learning-node-core" cx={x} cy={y} r={node.type === 'topic' ? 17 : 14} />
                        <text className="learning-node-symbol" x={x} y={y + 4} textAnchor="middle">
                          {node.type === 'topic' ? 'T' : node.type === 'concept' ? 'C' : '✦'}
                        </text>
                        <text className="learning-node-label" x={labelX} y={labelY + 3} textAnchor={anchor}>
                          {shortTitle}
                        </text>
                      </g>
                    )
                  })}
                </svg>
              </div>
            </div>
          ) : (
            <div className="learning-graph-empty">
              No nodes match this search or filter. Try another selection.
            </div>
          )}

          <p className="learning-graph-hint">
            <Sparkles size={13} />
            Click a node to reveal its highlighted content, source book and related ideas.
          </p>
        </section>
      </section>

      {selectedNode && (
        <div className="learning-detail-backdrop" onClick={() => setSelectedNode(null)}>
          <aside className="learning-detail-panel" onClick={event => event.stopPropagation()}>
            <button
              className="learning-detail-close"
              onClick={() => setSelectedNode(null)}
              aria-label="Close details"
            >
              <X size={19} />
            </button>

            <div className={`learning-detail-icon ${selectedNode.type}`}>
              {selectedNode.type === 'topic'
                ? <Brain size={25} />
                : selectedNode.type === 'concept'
                  ? <Lightbulb size={25} />
                  : getAnnotationIcon(selectedNode.annotation_type)}
            </div>

            <span className="learning-detail-eyebrow">
              {selectedNode.type === 'topic'
                ? 'LEARNING TOPIC'
                : selectedNode.type === 'concept'
                  ? 'DISCOVERED CONCEPT'
                  : `SAVED ${selectedNode.annotation_type || 'IDEA'}`.toUpperCase()}
            </span>

            <h2>
              {selectedNode.type === 'annotation'
                ? (selectedNode.content || 'Saved learning idea').split(/[.!?\n]/)[0].slice(0, 76)
                : getGraphNodeTitle(selectedNode)}
            </h2>

            {selectedNode.type === 'annotation' ? (
              <>
                <div className="learning-detail-content">
                  <span className="learning-detail-content-label">HIGHLIGHTED CONTENT</span>
                  {selectedNode.content || 'No highlighted content available.'}
                </div>
                <div className="learning-detail-meta learning-friendly-meta">
                  <span>
                    <BookOpen size={15} />
                    {selectedNode.book_title ||
                      selectedNode.source_references?.[0]?.book_title ||
                      'Your saved book'}
                  </span>
                  {selectedNode.page_number != null && (
                    <span>Page {selectedNode.page_number}</span>
                  )}
                </div>
              </>
            ) : selectedNode.type === 'concept' ? (
              <p className="learning-detail-description">
                {selectedNode.description || 'A concept discovered from your saved reading material.'}
              </p>
            ) : (
              <p className="learning-detail-description">
                Explore the saved ideas and concepts connected to this topic.
              </p>
            )}

            <section className="learning-mini-network">
              <div className="learning-mini-network-heading">
                <div>
                  <h3>Related learning nodes</h3>
                  <p>Explore the ideas directly connected to this selection.</p>
                </div>
                <span>{selectedRelatedNodes.length}</span>
              </div>

              {selectedRelatedNodes.length > 0 ? (
                <div className="learning-mini-network-list">
                  <div className="learning-mini-center">
                    <span className={`learning-mini-dot ${selectedNode.type}`} />
                    <strong>{getGraphNodeTitle(selectedNode).slice(0, 42)}</strong>
                  </div>
                  <div className="learning-mini-branches">
                    {selectedRelatedNodes.map(related => (
                      <button
                        type="button"
                        key={related.id}
                        className={`learning-mini-node ${related.type}`}
                        onClick={() => setSelectedNode(related)}
                        title={`Explore ${getGraphNodeTitle(related)}`}
                      >
                        <span className={`learning-mini-dot ${related.type}`} />
                        <span>{getGraphNodeTitle(related).slice(0, 54)}</span>
                        <ChevronRight size={14} />
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="learning-mini-empty">No directly connected nodes are available yet.</p>
              )}
            </section>

            {selectedNode.type === 'concept' && selectedNode.source_references?.length ? (
              <section className="learning-source-references">
                <h3><BookOpen size={16} /> Mentioned in your reading</h3>
                {selectedNode.source_references.map((reference, index) => (
                  <div
                    className="learning-source-reference"
                    key={reference.annotation_id || `${reference.book_title || 'book'}-${reference.page_number}-${index}`}
                  >
                    <span>{reference.book_title || 'Your saved book'}</span>
                    {reference.page_number != null && <strong>Page {reference.page_number}</strong>}
                    {reference.content && <p>{reference.content}</p>}
                  </div>
                ))}
              </section>
            ) : null}
          </aside>
        </div>
      )}

      <p className="learning-caption">
        Your learning map is generated from the real topics, concepts and relationships
        returned by your Personal Knowledge Agent.
      </p>
    </div>
  )
}

export default KnowledgeGraph
