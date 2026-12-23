
import { useEffect, useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import {
  BookOpen,
  Bookmark,
  Brain,
  Clock3,
  FileText,
  Globe,
  Lock,
  RefreshCw,
  Search,
  Sparkles,
  StickyNote,
  ArrowRight,
  Library
} from 'lucide-react'

import {
  knowledgeApi,
  type Annotation
} from '../../services/knowledgeApi'

import './MyKnowledge.css'

type FilterType = 'all' | 'highlight' | 'note' | 'bookmark'

interface BookSummary {
  book_id: string
  filename: string
  page_count: number
}

interface MyKnowledgeProps {
  books: BookSummary[]
  onOpenAnnotation: (
    bookId: string,
    pageNumber: number,
    annotationId?: string
  ) => void
}

function formatDate(value: string) {
  if (!value) return 'Date unavailable'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return 'Date unavailable'

  return date.toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  })
}

function getBookTitle(filename: string) {
  return filename.replace(/\.pdf$/i, '').replace(/[_-]/g, ' ')
}

function MyKnowledge({
  books = [],
  onOpenAnnotation = () => {}
}: MyKnowledgeProps) {
  const [annotations, setAnnotations] = useState<Annotation[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [activeFilter, setActiveFilter] = useState<FilterType>('all')
  const [selectedBookId, setSelectedBookId] = useState<string | null>(null)

  const loadAnnotations = async () => {
    setLoading(true)
    setError('')

    try {
      const response = await knowledgeApi.getAnnotations()
      setAnnotations(response.result || [])
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load your saved knowledge.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadAnnotations()
  }, [])

  // Only show books that contain saved annotations.
  const booksWithAnnotations = useMemo(() => {
    const savedBookIds = new Set(
      annotations.map((annotation) => annotation.book_id)
    )

    return books.filter((book) => savedBookIds.has(book.book_id))
  }, [annotations, books])

  // Keep the selected book valid when annotations are refreshed.
  useEffect(() => {
    if (booksWithAnnotations.length === 0) {
      setSelectedBookId(null)
      return
    }

    const selectionExists = booksWithAnnotations.some(
      (book) => book.book_id === selectedBookId
    )

    if (!selectionExists) {
      setSelectedBookId(booksWithAnnotations[0].book_id)
    }
  }, [booksWithAnnotations, selectedBookId])

  const selectedBook = booksWithAnnotations.find(
    (book) => book.book_id === selectedBookId
  )

  const bookAnnotations = useMemo(() => {
    if (!selectedBookId) return []

    return annotations.filter(
      (annotation) => annotation.book_id === selectedBookId
    )
  }, [annotations, selectedBookId])

  const filteredAnnotations = useMemo(() => {
    return bookAnnotations.filter((annotation) => {
      const matchesType =
        activeFilter === 'all' ||
        annotation.annotation_type === activeFilter

      const searchValue = searchTerm.trim().toLowerCase()

      const matchesSearch =
        !searchValue ||
        annotation.content.toLowerCase().includes(searchValue) ||
        annotation.topics.some((topic) =>
          topic.category.toLowerCase().includes(searchValue)
        )

      return matchesType && matchesSearch
    })
  }, [bookAnnotations, activeFilter, searchTerm])

  const counts = useMemo(() => ({
    all: bookAnnotations.length,
    highlight: bookAnnotations.filter(
      (item) => item.annotation_type === 'highlight'
    ).length,
    note: bookAnnotations.filter(
      (item) => item.annotation_type === 'note'
    ).length,
    bookmark: bookAnnotations.filter(
      (item) => item.annotation_type === 'bookmark'
    ).length
  }), [bookAnnotations])

  const totalCounts = useMemo(() => ({
    all: annotations.length,
    highlight: annotations.filter(
      (item) => item.annotation_type === 'highlight'
    ).length,
    note: annotations.filter(
      (item) => item.annotation_type === 'note'
    ).length,
    bookmark: annotations.filter(
      (item) => item.annotation_type === 'bookmark'
    ).length
  }), [annotations])

  const getAnnotationIcon = (type: string) => {
    switch (type) {
      case 'highlight':
        return <FileText size={18} />
      case 'note':
        return <StickyNote size={18} />
      case 'bookmark':
        return <Bookmark size={18} />
      default:
        return <BookOpen size={18} />
    }
  }

  const handleOpenAnnotation = (annotation: Annotation) => {
    if (annotation.page_number === null) return

   onOpenAnnotation(
    annotation.book_id,
    annotation.page_number,
    annotation.id
   )
  }

  return (
    <div className="knowledge-page">

      {/* Header */}
      <div className="knowledge-header">
        <div>
          <span className="eyebrow">
            <Sparkles size={13} />
            PERSONAL KNOWLEDGE
          </span>

          <h1>My Knowledge</h1>

          <p>
            Your personal learning space, organised around the books
            you've explored.
          </p>
        </div>

        <button
          className="knowledge-refresh"
          onClick={loadAnnotations}
          disabled={loading}
          title="Refresh annotations"
        >
          <RefreshCw
            size={16}
            className={loading ? 'spinning' : ''}
          />
          Refresh
        </button>
      </div>

      {/* Overall Statistics */}
      <div className="knowledge-stats">

        <div className="knowledge-stat-card">
          <div className="knowledge-stat-icon purple">
            <Brain size={20} />
          </div>
          <div>
            <span>Total saved</span>
            <strong>{totalCounts.all}</strong>
          </div>
        </div>

        <div className="knowledge-stat-card">
          <div className="knowledge-stat-icon yellow">
            <FileText size={20} />
          </div>
          <div>
            <span>Highlights</span>
            <strong>{totalCounts.highlight}</strong>
          </div>
        </div>

        <div className="knowledge-stat-card">
          <div className="knowledge-stat-icon blue">
            <StickyNote size={20} />
          </div>
          <div>
            <span>Notes</span>
            <strong>{totalCounts.note}</strong>
          </div>
        </div>

        <div className="knowledge-stat-card">
          <div className="knowledge-stat-icon pink">
            <Bookmark size={20} />
          </div>
          <div>
            <span>Bookmarks</span>
            <strong>{totalCounts.bookmark}</strong>
          </div>
        </div>

      </div>

      {loading ? (
        <div className="knowledge-state">
          <RefreshCw size={25} className="spinning" />
          <h3>Loading your knowledge...</h3>
          <p>Retrieving your saved annotations.</p>
        </div>
      ) : error ? (
        <div className="knowledge-state error">
          <Brain size={28} />
          <h3>Unable to load knowledge</h3>
          <p>{error}</p>

          <button
            className="primary-button"
            onClick={loadAnnotations}
          >
            Try again
          </button>
        </div>
      ) : annotations.length === 0 ? (
        <div className="knowledge-state">
          <div className="knowledge-empty-icon">
            <BookOpen size={27} />
          </div>
          <h3>Your knowledge space is waiting</h3>
          <p>
            Save highlights, notes and bookmarks while reading.
            Your books will appear here once you save something.
          </p>
        </div>
      ) : booksWithAnnotations.length === 0 ? (
        <div className="knowledge-state">
          <Library size={28} />
          <h3>Books could not be matched</h3>
          <p>
            Your saved annotations were found, but their book details
            are not available in the current book collection.
          </p>
        </div>
      ) : (
        <>
          {/* Bookshelf */}
          <section className="knowledge-bookshelf">
            <div className="knowledge-list-header">
              <div>
                <h2>Your bookshelf</h2>
                <p>
                  {booksWithAnnotations.length} books with saved knowledge
                </p>
              </div>
            </div>

            <div className="knowledge-book-grid">
              {booksWithAnnotations.map((book) => {
                const bookCount = annotations.filter(
                  (item) => item.book_id === book.book_id
                ).length

                const isSelected = selectedBookId === book.book_id

                return (
                  <button
                    key={book.book_id}
                    type="button"
                    className={`knowledge-book-card ${
                      isSelected ? 'selected' : ''
                    }`}
                    onClick={() => {
                      setSelectedBookId(book.book_id)
                      setSearchTerm('')
                      setActiveFilter('all')
                    }}
                  >
                    <div className="knowledge-book-cover">
                      <BookOpen size={29} />
                    </div>

                    <div className="knowledge-book-info">
                      <strong>{getBookTitle(book.filename)}</strong>
                      <span>
                        {bookCount} saved {bookCount === 1 ? 'item' : 'items'}
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>
          </section>

          {/* Selected Book */}
          {selectedBook && (
            <section className="knowledge-selected-book">

              <div className="knowledge-selected-header">
                <div>
                  <span className="eyebrow">
                    <Library size={13} />
                    SELECTED BOOK
                  </span>

                  <h2>{getBookTitle(selectedBook.filename)}</h2>

                  <p>
                    {bookAnnotations.length} saved items
                    {' · '}
                    {selectedBook.page_count} pages
                  </p>
                </div>
              </div>

              <div className="knowledge-workspace-grid">
                {/* Search and Filters */}
                <aside className="knowledge-filter-panel">
                  <div className="knowledge-panel-heading">
                    <span>FIND SAVED ITEMS</span>
                    <small>{bookAnnotations.length} total</small>
                  </div>

                  <div className="knowledge-search">
                    <Search size={17} />
                    <input
                      type="text"
                      placeholder="Search knowledge or topics..."
                      value={searchTerm}
                      onChange={(event) => setSearchTerm(event.target.value)}
                    />
                  </div>

                  <div className="knowledge-filters">
                    {([
                      ['all', 'All items'],
                      ['highlight', 'Highlights'],
                      ['note', 'Notes'],
                      ['bookmark', 'Bookmarks']
                    ] as [FilterType, string][]).map(([type, label]) => (
                      <button
                        key={type}
                        type="button"
                        className={`knowledge-filter ${activeFilter === type ? 'selected' : ''}`}
                        onClick={() => setActiveFilter(type)}
                      >
                        <span className="knowledge-filter-label">{label}</span>
                        <span className="knowledge-filter-count">{counts[type]}</span>
                      </button>
                    ))}
                  </div>

                  <div className="knowledge-filter-hint">
                    <Sparkles size={15} />
                    <p>Your saved thoughts, highlights and bookmarks from this book.</p>
                  </div>
                </aside>

                {/* Saved annotations */}
                <div className="knowledge-results-panel">
                  <div className="knowledge-list-header">
                    <div>
                      <h2>Saved knowledge</h2>
                      <p>{filteredAnnotations.length} of {bookAnnotations.length} items</p>
                    </div>
                  </div>

                  {filteredAnnotations.length === 0 ? (
                    <div className="knowledge-state">
                      <Search size={25} />
                      <h3>No matching annotations</h3>
                      <p>Try another search term or select a different filter.</p>
                      <button
                        className="knowledge-clear"
                        onClick={() => {
                          setSearchTerm('')
                          setActiveFilter('all')
                        }}
                      >
                        Clear filters
                      </button>
                    </div>
                  ) : (
                    <div className="knowledge-annotation-list">
                      {filteredAnnotations.map((annotation) => (
                        <article
                          className={`knowledge-annotation-card ${annotation.annotation_type}`}
                          key={annotation.id}
                          style={annotation.annotation_type === 'highlight' && annotation.highlight_color
                            ? { '--annotation-color': annotation.highlight_color } as CSSProperties
                            : undefined}
                        >
                          <div className={`annotation-type-icon ${annotation.annotation_type}`}>
                            {getAnnotationIcon(annotation.annotation_type)}
                          </div>

                          <div className="annotation-main">
                            <div className="annotation-topline">
                              <span className={`annotation-type-label ${annotation.annotation_type}`}>
                                {annotation.annotation_type}
                              </span>
                              {annotation.annotation_type === 'highlight' && annotation.highlight_color && (
                                <span className="annotation-color-label">
                                  <i /> Saved colour
                                </span>
                              )}
                              <span className="annotation-visibility">
                                {annotation.visibility === 'public' ? <Globe size={13} /> : <Lock size={13} />}
                                {annotation.visibility}
                              </span>
                            </div>

                            <p className="annotation-content">{annotation.content}</p>

                            {annotation.topics.length > 0 && (
                              <div className="annotation-topics">
                                {annotation.topics.map((topic) => (
                                  <span
                                    className="annotation-topic"
                                    key={topic.category}
                                    title={`Confidence: ${(topic.confidence * 100).toFixed(0)}%`}
                                  >
                                    {topic.category}
                                    <small>{(topic.confidence * 100).toFixed(0)}%</small>
                                  </span>
                                ))}
                              </div>
                            )}

                            <div className="annotation-metadata">
                              <span><BookOpen size={13} />{annotation.page_number !== null ? `Page ${annotation.page_number}` : 'Page unavailable'}</span>
                              <span><Clock3 size={13} />{formatDate(annotation.created_at)}</span>
                              <span><RefreshCw size={12} />{annotation.revisit_count} revisits</span>
                            </div>

                            <button
                              type="button"
                              className="knowledge-open-annotation"
                              onClick={() => handleOpenAnnotation(annotation)}
                              disabled={annotation.page_number === null}
                            >
                              Open in reader <ArrowRight size={14} />
                            </button>
                          </div>
                        </article>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </section>
          )}
        </>
      )}

    </div>
  )
}

export default MyKnowledge
