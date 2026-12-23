
import { useState } from 'react'
import {
  Search,
  GitCompareArrows,
  BookOpen,
  Brain,
  Sparkles,
  FileText,
  StickyNote,
  Bookmark,
  ArrowRight,
  Quote,
  AlertCircle,
  LoaderCircle,
  Network,
  Lightbulb,
  RefreshCw,
} from 'lucide-react'

import {
  crossBookApi,
  type CrossBookSearchResponse,
  type CrossBookCompareResponse,
  type CrossBookAnnotation,
} from '../../services/knowledgeApi'

import './CrossBookIntelligence.css'

interface BookSummary {
  book_id: string
  filename: string
  page_count: number
}

interface CrossBookIntelligenceProps {
  books: BookSummary[]
  onOpenAnnotation: (
    bookId: string,
    pageNumber: number,
    annotationId?: string
  ) => void
}

type Mode = 'search' | 'compare'

function CrossBookIntelligence({
  books,
  onOpenAnnotation,
}: CrossBookIntelligenceProps) {
  const [query, setQuery] = useState('')
  const [mode, setMode] = useState<Mode>('search')
  const [includeBookmarks, setIncludeBookmarks] = useState(false)

  const [searchData, setSearchData] =
    useState<CrossBookSearchResponse['data'] | null>(null)

  const [compareData, setCompareData] =
    useState<CrossBookCompareResponse['data'] | null>(null)

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const bookName = (bookId: string) =>
    books.find((book) => book.book_id === bookId)?.filename
      .replace(/\.pdf$/i, '') || 'Unknown book'

  const handleSearch = async () => {
    const cleanedQuery = query.trim()

    if (!cleanedQuery) {
      setError('Enter a topic or concept to explore.')
      return
    }

    setLoading(true)
    setError('')
    setSearchData(null)
    setCompareData(null)

    try {
      if (mode === 'search') {
        const response = await crossBookApi.search(
          cleanedQuery,
          20,
          includeBookmarks
        )

        if (!response.success) {
          throw new Error('The search could not be completed.')
        }

        setSearchData(response.data)
      } else {
        const response = await crossBookApi.compare(
          cleanedQuery,
          20,
          includeBookmarks
        )

        if (!response.success) {
          throw new Error('The comparison could not be completed.')
        }

        setCompareData(response.data)
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Something went wrong. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  const renderAnnotation = (annotation: CrossBookAnnotation) => {
    const Icon =
      annotation.annotation_type === 'highlight'
        ? FileText
        : annotation.annotation_type === 'note'
          ? StickyNote
          : Bookmark

    return (
      <article
        className="cross-result-card"
        key={annotation.annotation_id}
      >
        <div className={`cross-result-icon ${annotation.annotation_type}`}>
          <Icon size={18} />
        </div>

        <div className="cross-result-content">
          <div className="cross-result-meta">
            <span className={`cross-type ${annotation.annotation_type}`}>
              {annotation.annotation_type}
            </span>

            <span className={`cross-match ${annotation.match_type}`}>
              {annotation.match_type === 'direct'
                ? 'Direct match'
                : 'Related concept'}
            </span>

            {annotation.page_number && (
              <span>Page {annotation.page_number}</span>
            )}
          </div>

          <p>{annotation.content}</p>

          {annotation.topics?.length > 0 && (
            <div className="cross-tags">
              {annotation.topics.map((topic, index) => (
                <span key={`${topic.category}-${index}`}>
                  {topic.category}
                </span>
              ))}
            </div>
          )}

          <button
            className="cross-source-button"
            disabled={!annotation.page_number}
            onClick={() => {
              if (annotation.page_number) {
                onOpenAnnotation(
                  annotation.book_id,
                  annotation.page_number,
                  annotation.annotation_id
                )
              }
            }}
          >
            Open source in reader
            <ArrowRight size={14} />
          </button>
        </div>
      </article>
    )
  }

  const renderSearchResults = () => {
    if (!searchData) return null

    if (searchData.total_matches === 0) {
      return (
        <div className="cross-state">
          <Brain size={35} />
          <h3>No matching knowledge found</h3>
          <p>
            Try another topic or save more highlights and notes
            related to this concept.
          </p>
        </div>
      )
    }

    return (
      <section className="cross-results-section">
        <div className="cross-results-heading">
          <div>
            <h2>Knowledge discovered</h2>
            <p>
              Results for "{searchData.query}"
            </p>
          </div>
          <span className="cross-result-count">
            {searchData.total_matches} matches
          </span>
        </div>

        <div className="cross-stat-row">
          <div className="cross-stat">
            <BookOpen size={18} />
            <strong>{searchData.total_books}</strong>
            <span>Books connected</span>
          </div>

          <div className="cross-stat">
            <Network size={18} />
            <strong>{searchData.total_matches}</strong>
            <span>Knowledge matches</span>
          </div>
        </div>

        {searchData.books.map((group) => (
          <section
            className="cross-book-group"
            key={group.book_id}
          >
            <div className="cross-book-group-heading">
              <BookOpen size={18} />
              <div>
                <h3>{bookName(group.book_id)}</h3>
                <span>
                  {group.annotation_count} saved items
                </span>
              </div>
            </div>

            <div className="cross-result-list">
              {group.annotations.map(renderAnnotation)}
            </div>
          </section>
        ))}
      </section>
    )
  }

  const renderComparison = () => {
    if (!compareData) return null

    const analysis = compareData.analysis

    return (
      <section className="cross-comparison">
        <div className="cross-results-heading">
          <div>
            <h2>AI knowledge comparison</h2>
            <p>
              Analysis of "{analysis.topic}"
            </p>
          </div>
          <span className="cross-result-count">
            {analysis.book_count} books
          </span>
        </div>

        {!analysis.comparison_possible && (
          <div className="cross-notice">
            <AlertCircle size={17} />
            Not enough cross-book evidence for a complete
            comparison yet. The available insights are shown below.
          </div>
        )}

        <div className="cross-summary-card">
          <div className="cross-summary-title">
            <Sparkles size={19} />
            <h3>Consolidated understanding</h3>
          </div>
          <p>{analysis.consolidated_summary}</p>
        </div>

        {analysis.common_themes.length > 0 && (
          <div className="cross-analysis-section">
            <h3>
              <Network size={18} />
              Common themes
            </h3>

            {analysis.common_themes.map((item, index) => (
              <article className="cross-insight-card" key={index}>
                <strong>{item.theme}</strong>
                <p>{item.explanation}</p>
              </article>
            ))}
          </div>
        )}

        {analysis.differences.length > 0 && (
          <div className="cross-analysis-section">
            <h3>
              <GitCompareArrows size={18} />
              Differences across books
            </h3>

            {analysis.differences.map((item, index) => (
              <article className="cross-insight-card" key={index}>
                <strong>{item.aspect}</strong>

                {item.explanations.map((explanation, i) => (
                  <div className="cross-book-explanation" key={i}>
                    <span>{bookName(explanation.book_id)}</span>
                    <p>{explanation.explanation}</p>
                  </div>
                ))}
              </article>
            ))}
          </div>
        )}

        {analysis.key_insights.length > 0 && (
          <div className="cross-analysis-section">
            <h3>
              <Lightbulb size={18} />
              Key insights
            </h3>

            {analysis.key_insights.map((item, index) => (
              <article className="cross-insight-card" key={index}>
                <p>{item.insight}</p>
              </article>
            ))}
          </div>
        )}

        {analysis.citations.length > 0 && (
          <div className="cross-analysis-section">
            <h3>
              <Quote size={18} />
              Sources and evidence
            </h3>

            {analysis.citations.map((citation, index) => (
              <article className="cross-citation" key={index}>
                <div>
                  <strong>{bookName(citation.book_id)}</strong>
                  <span>Page {citation.page_number}</span>
                </div>

                <p>{citation.evidence}</p>

                <button
                  className="cross-source-button"
                  onClick={() =>
                    onOpenAnnotation(
                      citation.book_id,
                      citation.page_number,
                      citation.annotation_id
                    )
                  }
                >
                  Open cited page
                  <ArrowRight size={14} />
                </button>
              </article>
            ))}
          </div>
        )}
      </section>
    )
  }

  return (
    <div className="cross-page">
      <header className="cross-header">
        <div>
          <span className="eyebrow">
            PERSONAL INTELLIGENCE / RESEARCH
          </span>

          <h1>Cross-Book Intelligence</h1>

          <p>
            Connect ideas, discover patterns and build a deeper
            understanding across your books.
          </p>
        </div>

        <div className="cross-header-icon">
          <Brain size={29} />
        </div>
      </header>

      <section className="cross-hero">
        <div className="cross-hero-icon">
          <Sparkles size={22} />
        </div>

        <div className="cross-hero-content">
          <h2>Your knowledge, connected.</h2>
          <p>
            Explore concepts across {books.length} books using
            your saved highlights, notes and bookmarks.
          </p>
        </div>
      </section>

      <section className="cross-search-panel">
        <div className="cross-mode-tabs">
          <button
            className={mode === 'search' ? 'active' : ''}
            onClick={() => {
              setMode('search')
              setError('')
            }}
          >
            <Search size={16} />
            Knowledge Search
          </button>

          <button
            className={mode === 'compare' ? 'active' : ''}
            onClick={() => {
              setMode('compare')
              setError('')
            }}
          >
            <GitCompareArrows size={16} />
            Compare Books
          </button>
        </div>

        <div className="cross-search-description">
          <h2>
            {mode === 'search'
              ? 'What would you like to explore?'
              : 'What concept would you like to compare?'}
          </h2>

          <p>
            {mode === 'search'
              ? 'Find relevant knowledge from your saved annotations across different books.'
              : 'Discover common themes, differences and insights from your reading.'}
          </p>
        </div>

        <form
          className="cross-search-form"
          onSubmit={(event) => {
            event.preventDefault()
            void handleSearch()
          }}
        >
          <Search size={19} />

          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="e.g. Supervised Learning, Neural Networks..."
            aria-label="Enter a topic to explore"
          />

          <button type="submit" disabled={loading || !query.trim()}>
            {loading ? (
              <LoaderCircle className="spinning" size={17} />
            ) : mode === 'search' ? (
              'Search'
            ) : (
              'Compare'
            )}
            {!loading && <ArrowRight size={16} />}
          </button>
        </form>

        <label className="cross-bookmark-option">
          <input
            type="checkbox"
            checked={includeBookmarks}
            onChange={(event) =>
              setIncludeBookmarks(event.target.checked)
            }
          />
          Include bookmarks in results
        </label>

        {error && (
          <div className="cross-error">
            <AlertCircle size={17} />
            {error}
          </div>
        )}
      </section>

      {loading && (
        <div className="cross-state">
          <LoaderCircle className="spinning" size={32} />
          <h3>
            {mode === 'search'
              ? 'Exploring your knowledge...'
              : 'Comparing your books...'}
          </h3>
          <p>
            Analyzing saved annotations and finding meaningful
            connections.
          </p>
        </div>
      )}

      {!loading && renderSearchResults()}
      {!loading && renderComparison()}

      {!loading && !searchData && !compareData && !error && (
        <div className="cross-welcome-state">
          <div className="cross-welcome-icon">
            <GitCompareArrows size={29} />
          </div>
          <h3>Think beyond a single book</h3>
          <p>
            Search for a topic to discover related ideas, or compare
            how different books explain the same concept.
          </p>
        </div>
      )}

      {(searchData || compareData) && (
        <button
          className="cross-reset-button"
          onClick={() => {
            setSearchData(null)
            setCompareData(null)
            setQuery('')
            setError('')
          }}
        >
          <RefreshCw size={14} />
          Start a new exploration
        </button>
      )}
    </div>
  )
}

export default CrossBookIntelligence
