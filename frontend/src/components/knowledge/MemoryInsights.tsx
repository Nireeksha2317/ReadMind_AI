
import { useEffect, useMemo, useState } from 'react'
import {
  Brain,
  BookOpen,
  Clock3,
  RefreshCw,
  Sparkles,
  FileText,
  StickyNote,
  Bookmark,
  RotateCcw,
  AlertCircle,
  ArrowRight
} from 'lucide-react'

import {
  knowledgeApi,
  type Annotation
} from '../../services/knowledgeApi'

import './MemoryInsights.css'

interface BookSummary {
  book_id: string
  filename: string
  page_count: number
}

interface MemoryInsightsProps {
  books: BookSummary[]
  onOpenAnnotation: (
    bookId: string,
    pageNumber: number,
    annotationId?: string
  ) => void
}

type MemoryFilter =
  | 'all'
  | 'never'
  | 'revision'
  | 'frequent'
  | 'recent'

type MemoryAnnotation = Annotation & {
  days_since_review?: number
  review_status?: string
}

interface MemoryAnalysis {
  total_annotations: number
  never_revisited_count: number
  needs_revision_count: number
  frequently_revisited_count: number
  recently_reviewed_count: number
  never_revisited: MemoryAnnotation[]
  needs_revision: MemoryAnnotation[]
  frequently_revisited: MemoryAnnotation[]
  recently_reviewed: MemoryAnnotation[]
  forgotten_after_days: number
  status: string
}

interface MemoryResponse {
  result: MemoryAnalysis
  status: string
}

const FILTERS: { id: MemoryFilter; label: string }[] = [
  { id: 'all', label: 'All knowledge' },
  { id: 'never', label: 'Never revisited' },
  { id: 'revision', label: 'Needs revision' },
  { id: 'frequent', label: 'Frequently revisited' },
  { id: 'recent', label: 'Recently reviewed' }
]

function formatDate(value?: string | null) {
  if (!value) return 'Not reviewed yet'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable'
  }

  return date.toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  })
}

function getBookTitle(filename?: string) {
  if (!filename) return 'Unknown book'

  return filename
    .replace(/\.pdf$/i, '')
    .replace(/[_-]/g, ' ')
}

function getAnnotationIcon(type: string) {
  switch (type) {
    case 'highlight':
      return <FileText size={19} />
    case 'note':
      return <StickyNote size={19} />
    case 'bookmark':
      return <Bookmark size={19} />
    default:
      return <BookOpen size={19} />
  }
}

function getStatusLabel(status: MemoryFilter) {
  switch (status) {
    case 'never':
      return 'Never revisited'
    case 'revision':
      return 'Needs revision'
    case 'frequent':
      return 'Frequently revisited'
    case 'recent':
      return 'Recently reviewed'
    default:
      return 'Saved knowledge'
  }
}

function getStatusClass(status: MemoryFilter) {
  switch (status) {
    case 'never':
      return 'status-never'
    case 'revision':
      return 'status-revision'
    case 'frequent':
      return 'status-frequent'
    case 'recent':
      return 'status-recent'
    default:
      return 'status-recent'
  }
}

function MemoryInsights({
  books = [],
  onOpenAnnotation = () => {}
}: MemoryInsightsProps) {
  const [memory, setMemory] = useState<MemoryAnalysis | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [activeFilter, setActiveFilter] =
    useState<MemoryFilter>('all')

  const loadMemory = async () => {
    setLoading(true)
    setError('')

    try {
      const response = await knowledgeApi.getMemory() as MemoryResponse

      if (!response?.result) {
        throw new Error('The memory analysis response was empty.')
      }

      setMemory(response.result)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load your memory insights.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadMemory()
  }, [])

  const annotationsByFilter = useMemo(() => {
    if (!memory) {
      return {
        all: [] as MemoryAnnotation[],
        never: [] as MemoryAnnotation[],
        revision: [] as MemoryAnnotation[],
        frequent: [] as MemoryAnnotation[],
        recent: [] as MemoryAnnotation[]
      }
    }

    const unique = new Map<string, MemoryAnnotation>()

    const addUnique = (items: MemoryAnnotation[]) => {
      items.forEach((item) => {
        if (!unique.has(item.id)) {
          unique.set(item.id, item)
        }
      })
    }

    // Revision candidates take priority in the combined list.
    addUnique(memory.needs_revision)
    addUnique(memory.never_revisited)
    addUnique(memory.frequently_revisited)
    addUnique(memory.recently_reviewed)

    return {
      all: Array.from(unique.values()),
      never: memory.never_revisited,
      revision: memory.needs_revision,
      frequent: memory.frequently_revisited,
      recent: memory.recently_reviewed
    }
  }, [memory])

  const filteredAnnotations = annotationsByFilter[activeFilter]

  const getBookName = (bookId: string) => {
    const book = books.find((item) => item.book_id === bookId)
    return getBookTitle(book?.filename)
  }

  const getAnnotationStatus = (
    annotation: MemoryAnnotation
  ): MemoryFilter => {
    if (memory?.needs_revision.some((item) => item.id === annotation.id)) {
      return 'revision'
    }

    if (memory?.frequently_revisited.some((item) => item.id === annotation.id)) {
      return 'frequent'
    }

    if (memory?.recently_reviewed.some((item) => item.id === annotation.id)) {
      return 'recent'
    }

    return 'never'
  }

  const handleOpen = (annotation: MemoryAnnotation) => {
    if (annotation.page_number === null) return

   onOpenAnnotation(
    annotation.book_id,
    annotation.page_number,
    annotation.id
   )
  }

  const total = memory?.total_annotations ?? 0

  const getPercentage = (count: number) => {
    if (!total) return 0
    return Math.min(100, Math.round((count / total) * 100))
  }

  return (
    <div className="memory-page">

      {/* Header */}
      <div className="memory-header">
        <div>
          <span className="eyebrow">
            <Sparkles size={14} />
            PERSONAL INTELLIGENCE
          </span>

          <h1>Memory Insights</h1>

          <p>
            Understand what you remember, what you revisit,
            and what deserves another look.
          </p>
        </div>

        <button
          type="button"
          className="memory-refresh"
          onClick={loadMemory}
          disabled={loading}
        >
          <RefreshCw
            size={16}
            className={loading ? 'memory-spinner' : ''}
          />
          Refresh insights
        </button>
      </div>

      {loading ? (
        <div className="memory-state">
          <RefreshCw size={28} className="memory-spinner" />
          <h3>Analysing your learning memory...</h3>
          <p>Reviewing your saved knowledge and revisit history.</p>
        </div>
      ) : error ? (
        <div className="memory-state memory-error">
          <AlertCircle size={30} />
          <h3>Unable to load memory insights</h3>
          <p>{error}</p>

          <button
            type="button"
            className="memory-primary-button"
            onClick={loadMemory}
          >
            Try again
          </button>
        </div>
      ) : !memory || total === 0 ? (
        <div className="memory-empty">
          <Brain size={32} />
          <h3>Your learning memory is just getting started</h3>
          <p>
            Save highlights, notes and bookmarks while reading.
            Your revisit patterns will appear here as you use them.
          </p>
        </div>
      ) : (
        <>
          {/* Statistics */}
          <section className="memory-stats">

            <div className="memory-stat-card">
              <div className="memory-stat-icon purple">
                <Brain size={21} />
              </div>
              <div>
                <span>Total saved knowledge</span>
                <strong>{memory.total_annotations}</strong>
              </div>
            </div>

            <div className="memory-stat-card">
              <div className="memory-stat-icon orange">
                <Clock3 size={21} />
              </div>
              <div>
                <span>Never revisited</span>
                <strong>{memory.never_revisited_count}</strong>
              </div>
            </div>

            <div className="memory-stat-card">
              <div className="memory-stat-icon red">
                <RotateCcw size={21} />
              </div>
              <div>
                <span>Needs revision</span>
                <strong>{memory.needs_revision_count}</strong>
              </div>
            </div>

            <div className="memory-stat-card">
              <div className="memory-stat-icon green">
                <Sparkles size={21} />
              </div>
              <div>
                <span>Frequently revisited</span>
                <strong>{memory.frequently_revisited_count}</strong>
              </div>
            </div>

          </section>

          {/* Memory overview */}
          <section className="memory-overview">
            <div className="memory-overview-heading">
              <div>
                <h2>Your memory overview</h2>
                <p>
                  A snapshot of how you interact with saved knowledge.
                </p>
              </div>

              <span className="memory-period">
                Revision threshold: {memory.forgotten_after_days} days
              </span>
            </div>

            <div className="memory-progress-list">

              <div>
                <div className="memory-progress-label">
                  <span>Never revisited</span>
                  <strong>{getPercentage(memory.never_revisited_count)}%</strong>
                </div>
                <div className="memory-progress-track">
                  <div
                    className="memory-progress-fill orange-fill"
                    style={{
                      width: `${getPercentage(memory.never_revisited_count)}%`
                    }}
                  />
                </div>
              </div>

              <div>
                <div className="memory-progress-label">
                  <span>Recently reviewed</span>
                  <strong>{getPercentage(memory.recently_reviewed_count)}%</strong>
                </div>
                <div className="memory-progress-track">
                  <div
                    className="memory-progress-fill green-fill"
                    style={{
                      width: `${getPercentage(memory.recently_reviewed_count)}%`
                    }}
                  />
                </div>
              </div>

              <div>
                <div className="memory-progress-label">
                  <span>Frequently revisited</span>
                  <strong>{getPercentage(memory.frequently_revisited_count)}%</strong>
                </div>
                <div className="memory-progress-track">
                  <div
                    className="memory-progress-fill purple-fill"
                    style={{
                      width: `${getPercentage(memory.frequently_revisited_count)}%`
                    }}
                  />
                </div>
              </div>

            </div>
          </section>

          {/* Filters */}
          <div className="memory-filters">
            {FILTERS.map((filter) => (
              <button
                type="button"
                key={filter.id}
                className={activeFilter === filter.id ? 'selected' : ''}
                onClick={() => setActiveFilter(filter.id)}
              >
                {filter.label}
                <span>
                  {annotationsByFilter[filter.id].length}
                </span>
              </button>
            ))}
          </div>

          {/* Annotation list */}
          <section>
            <div className="memory-list-heading">
              <h2>{getStatusLabel(activeFilter)}</h2>
              <p>
                {filteredAnnotations.length} saved{' '}
                {filteredAnnotations.length === 1 ? 'item' : 'items'}
              </p>
            </div>

            {filteredAnnotations.length === 0 ? (
              <div className="memory-empty">
                <Brain size={29} />
                <h3>No knowledge in this category</h3>
                <p>
                  There are currently no saved items matching this
                  memory category.
                </p>
              </div>
            ) : (
              <div className="memory-annotation-list">
                {filteredAnnotations.map((annotation) => {
                  const status = activeFilter === 'all'
                    ? getAnnotationStatus(annotation)
                    : activeFilter

                  return (
                    <article
                      className="memory-annotation-card"
                      key={annotation.id}
                    >
                      <div
                        className={`memory-annotation-icon ${annotation.annotation_type}`}
                      >
                        {getAnnotationIcon(annotation.annotation_type)}
                      </div>

                      <div className="memory-annotation-content">

                        <div className="memory-annotation-top">
                          <span className={`memory-type ${annotation.annotation_type}`}>
                            {annotation.annotation_type}
                          </span>

                          <span className={`memory-status ${getStatusClass(status)}`}>
                            {getStatusLabel(status)}
                          </span>
                        </div>

                        <p className="memory-annotation-text">
                          {annotation.content}
                        </p>

                        <div className="memory-annotation-meta">
                          <span>
                            <BookOpen size={13} />
                            {getBookName(annotation.book_id)}
                          </span>

                          <span>
                            <FileText size={13} />
                            {annotation.page_number !== null
                              ? `Page ${annotation.page_number}`
                              : 'Page unavailable'}
                          </span>

                          <span>
                            <Clock3 size={13} />
                            {formatDate(annotation.last_viewed_at || annotation.created_at)}
                          </span>

                          <span>
                            <RefreshCw size={12} />
                            {annotation.revisit_count} revisits
                          </span>
                        </div>

                        {status === 'revision' &&
                          typeof annotation.days_since_review === 'number' && (
                            <p className="memory-visibility">
                              Not reviewed for {annotation.days_since_review} days
                            </p>
                          )}

                        <button
                          type="button"
                          className="memory-open-button"
                          onClick={() => handleOpen(annotation)}
                          disabled={annotation.page_number === null}
                        >
                          Open in reader <ArrowRight size={14} />
                        </button>
                      </div>
                    </article>
                  )
                })}
              </div>
            )}
          </section>

          <p className="memory-disclaimer">
            Memory insights are based on your saved private annotations
            and recorded revisit activity. Items needing revision are
            identified using a {memory.forgotten_after_days}-day threshold.
          </p>
        </>
      )}
    </div>
  )
}

export default MemoryInsights
