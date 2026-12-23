
import { useEffect, useState } from 'react'
import { Document, Page } from 'react-pdf'
import {
  BookOpen,
  Brain,
  History,
  LayoutDashboard,
  Library,
  Menu,
  MessageCircle,
  Network,
  
  Sparkles,
  X,
  Search,
  ArrowUpDown,
  GitCompareArrows,
  FileText,
  Trash2
} from 'lucide-react'

import PDFReader from './components/reader/PDFReader'
import type {
  ReadingAction,
  SelectedPassage,
  NewAnnotation
} from './components/reader/PDFReader'

import AIAssistant from './components/assistant/AIAssistant'
import MyKnowledge from './components/knowledge/MyKnowledge'
import KnowledgeGraph from './components/knowledge/KnowledgeGraph'
import MemoryInsights from './components/knowledge/MemoryInsights'
import CrossBookIntelligence from './components/knowledge/CrossBookIntelligence'
import PDFIngestion from './components/library/PDFIngestion'


import { knowledgeApi } from './services/knowledgeApi'

import './App.css'

type Page =
  | 'dashboard'
  | 'library'
  | 'reader'
  | 'ask-ai'
  | 'knowledge'
  | 'graph'
  | 'memory'
  | 'cross-book'
  | 'settings'

interface Book {
  book_id: string
  filename: string
  page_count: number
}

interface SelectedRequest {
  id: number
  passage: SelectedPassage
  action: ReadingAction
}

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

const navigation = [
  {
    section: 'WORKSPACE',
    items: [
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { id: 'library', label: 'My Library', icon: Library },
      { id: 'reader', label: 'Book Reader', icon: BookOpen },
      { id: 'ask-ai', label: 'Ask AI', icon: MessageCircle }
    ]
  },
  {
    section: 'PERSONAL INTELLIGENCE',
    items: [
      { id: 'knowledge', label: 'My Knowledge', icon: Brain },
      { id: 'graph', label: 'Knowledge Graph', icon: Network },
      { id: 'memory', label: 'Memory Insights', icon: History },
      { id: 'cross-book', label: 'Cross-Book Intelligence', icon: GitCompareArrows }
    ]
  }
] as const

const pageTitles: Record<Page, string> = {
  dashboard: 'Dashboard',
  library: 'My Library',
  reader: 'Book Reader',
  'ask-ai': 'Ask AI',
  knowledge: 'My Knowledge',
  graph: 'Knowledge Graph',
  memory: 'Memory Insights',
  settings: 'Settings',
  'cross-book': 'Cross-Book Intelligence',
}

// Normalize different possible book response formats.
function normalizeBooks(data: any): Book[] {
  const items = Array.isArray(data)
    ? data
    : data?.books || data?.result || data?.items || []

  if (!Array.isArray(items)) {
    return []
  }

  return items.map((item: any) => ({
    book_id: String(item.book_id ?? item.id ?? ''),
    filename: String(
      item.filename ?? item.title ?? item.name ?? 'Untitled Book'
    ),
    page_count: Number(
      item.page_count ?? item.total_pages ?? item.pages ?? 0
    )
  })).filter((book: Book) => book.book_id)
}

interface BookCoverProps {
  bookId: string
  title: string
}

function BookCover({ bookId, title }: BookCoverProps) {
  const [coverError, setCoverError] = useState(false)

  const coverUrl =
    `${API_BASE_URL}/books/${encodeURIComponent(bookId)}/file`

  return (
    <div className="library-book-cover">
      {!coverError ? (
        <Document
          file={coverUrl}
          loading={
            <div className="cover-loading">
              <BookOpen size={35} />
              <span>Loading cover...</span>
            </div>
          }
          onLoadError={() => setCoverError(true)}
        >
          <Page
            pageNumber={1}
            width={190}
            renderTextLayer={false}
            renderAnnotationLayer={false}
          />
        </Document>
      ) : (
        <div className="cover-fallback">
          <BookOpen size={42} />
          <span>READMIND AI</span>
          <strong>{title}</strong>
        </div>
      )}

      <span className="pdf-label">PDF</span>
    </div>
  )
}

function App() {
  const [activePage, setActivePage] = useState<Page>('dashboard')
  const [readerReturnPage, setReaderReturnPage] = useState<Page | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [books, setBooks] = useState<Book[]>([])
  const [selectedBook, setSelectedBook] = useState<Book | null>(null)

  const [libraryRefreshKey, setLibraryRefreshKey] = useState(0)

  const [deletingBookId, setDeletingBookId] = useState<string | null>(null)
  const [deleteError, setDeleteError] = useState('')

  const [librarySearch, setLibrarySearch] = useState('')
  const [librarySort, setLibrarySort] = useState('title-asc')

  const [booksLoading, setBooksLoading] = useState(true)
  const [booksError, setBooksError] = useState('')

  const [currentPage, setCurrentPage] = useState(1)

  const [selectedRequest, setSelectedRequest] =
    useState<SelectedRequest | null>(null)
  
  const [annotationIdToRevisit, setAnnotationIdToRevisit] =
    useState<string | null>(null)

  const bookId = selectedBook?.book_id || ''
  const bookTitle = selectedBook?.filename || 'Select a book'

  // Library statistics
const totalLibraryPages = books.reduce(
  (total, book) => total + (book.page_count || 0),
  0
)

// Search and sort the library collection
const filteredBooks = books
  .filter((book) =>
    book.filename
      .replace(/\.pdf$/i, '')
      .toLowerCase()
      .includes(librarySearch.trim().toLowerCase())
  )
  .sort((a, b) => {
    switch (librarySort) {
      case 'title-desc':
        return b.filename.localeCompare(a.filename)

      case 'pages-desc':
        return b.page_count - a.page_count

      case 'pages-asc':
        return a.page_count - b.page_count

      default:
        return a.filename.localeCompare(b.filename)
    }
  })

  const fileUrl = bookId
    ? `${API_BASE_URL}/books/${encodeURIComponent(bookId)}/file`
    : ''

  // Fetch all locally stored books.
  useEffect(() => {
    const fetchBooks = async () => {
      try {
        setBooksLoading(true)
        setBooksError('')

        const response = await fetch(`${API_BASE_URL}/books/`)

        if (!response.ok) {
          throw new Error(
            `Unable to load books. Server returned ${response.status}.`
          )
        }

        const data = await response.json()
        const loadedBooks = normalizeBooks(data)

        setBooks(loadedBooks)

        // Select the first book by default.
        setSelectedBook((currentBook) => {
  if (currentBook) {
    const updatedBook = loadedBooks.find(
      (book) => book.book_id === currentBook.book_id
    )

    if (updatedBook) {
      return updatedBook
    }
  }

  return loadedBooks[0] ?? null
})
      } catch (error) {
        setBooksError(
          error instanceof Error
            ? error.message
            : 'Unable to load your books.'
        )
      } finally {
        setBooksLoading(false)
      }
    }

    fetchBooks()
  }, [libraryRefreshKey])

  const navigateTo = (page: Page) => {
    setActivePage(page)
    setSidebarOpen(false)
  }

  const openBook = (book: Book) => {
    setSelectedBook(book)
    setCurrentPage(1)
    setSelectedRequest(null)
    setAnnotationIdToRevisit(null)
    navigateTo('reader')
  }


const handleDeleteBook = async (book: Book) => {
  const confirmed = window.confirm(
    `Are you sure you want to delete "${book.filename}"?\n\nThis will permanently remove the PDF, extracted content, chunks, and indexed vectors.`
  )

  if (!confirmed) return

  try {
    setDeletingBookId(book.book_id)
    setDeleteError('')

    const response = await fetch(
      `${API_BASE_URL}/books/${encodeURIComponent(book.book_id)}`,
      {
        method: 'DELETE'
      }
    )

    const data = await response.json().catch(() => ({}))

    if (!response.ok) {
      throw new Error(
        data.detail || `Unable to delete book. Server returned ${response.status}.`
      )
    }

    // If the deleted book is currently selected, clear it.
    if (selectedBook?.book_id === book.book_id) {
      setSelectedBook(null)

      if (activePage === 'reader' || activePage === 'ask-ai') {
        navigateTo('library')
      }
    }

    // Refresh the library.
    setLibraryRefreshKey((current) => current + 1)

  } catch (error) {
    setDeleteError(
      error instanceof Error
        ? error.message
        : 'Unable to delete the selected book.'
    )
  } finally {
    setDeletingBookId(null)
  }
}

  const openAnnotation = (
  annotationBookId: string,
  pageNumber: number,
  annotationId?: string
) => {
  const book = books.find(
    (item) => item.book_id === annotationBookId
  )

  if (!book) {
    setBooksError('The book associated with this annotation is unavailable.')
    return
  }

  setReaderReturnPage(
    activePage === 'cross-book' ? 'cross-book' : null
  )

  setSelectedBook(book)
  setCurrentPage(pageNumber)
  setSelectedRequest(null)
  setAnnotationIdToRevisit(annotationId ?? null)
  navigateTo('reader')
}
  const handlePassageAction = (
    passage: SelectedPassage,
    action: ReadingAction
  ) => {
    setSelectedRequest({
      id: Date.now(),
      passage,
      action
    })
  }

  // Save highlights, notes and bookmarks to Personal Knowledge.
  const handleSaveAnnotation = async (
    annotation: NewAnnotation
  ) => {
    if (!bookId) {
      throw new Error('Please select a book before saving an annotation.')
    }

    await knowledgeApi.createAnnotation({
      ...annotation,
      book_id: bookId
    })

    // Categorize the saved annotation.
    await knowledgeApi.categorize(bookId)
  }

  const renderPage = () => {
    switch (activePage) {
      case 'dashboard':
        return (
          <div className="page-content">
            <div className="welcome-section">
              <div>
                <span className="eyebrow">YOUR LEARNING SPACE</span>
                <h1>Welcome to ReadMind AI</h1>
                <p>
                  Understand more. Remember better. Build your knowledge.
                </p>
              </div>

              <div className="welcome-icon">
                <Brain size={30} />
              </div>
            </div>

            <section className="dashboard-feature">
              <div className="feature-icon">
                <BookOpen size={23} />
              </div>

              <div className="feature-content">
                <span className="eyebrow">CONTINUE LEARNING</span>

                <h2>
                  {selectedBook
                    ? selectedBook.filename.replace(/\.pdf$/i, '')
                    : 'Explore your book collection'}
                </h2>

                <p>
                  Continue reading and explore concepts with your AI companion.
                </p>

                <button
                  className="primary-button"
                  onClick={() => {
                    if (selectedBook) {
                      openBook(selectedBook)
                    } else {
                      navigateTo('library')
                    }
                  }}
                >
                  {selectedBook ? 'Open book' : 'Open library'}
                  <BookOpen size={16} />
                </button>
              </div>
            </section>

            <div className="section-heading">
              <div>
                <h2>Your personal intelligence</h2>
                <p>Explore and strengthen what you learn.</p>
              </div>
            </div>

            <div className="feature-grid">
              <button
                className="feature-card"
                onClick={() => navigateTo('knowledge')}
              >
                <span className="card-icon purple">
                  <Brain size={22} />
                </span>
                <strong>My Knowledge</strong>
                <span>
                  Explore your saved highlights, notes and topics.
                </span>
              </button>

              <button
                className="feature-card"
                onClick={() => navigateTo('graph')}
              >
                <span className="card-icon blue">
                  <Network size={22} />
                </span>
                <strong>Knowledge Graph</strong>
                <span>
                  Discover connections between your ideas.
                </span>
              </button>

              <button
                className="feature-card"
                onClick={() => navigateTo('memory')}
              >
                <span className="card-icon purple">
                  <History size={22} />
                </span>
                <strong>Memory Insights</strong>
                <span>
                  Find knowledge that may need revision.
                </span>
              </button>

              <button
                className="feature-card"
                onClick={() => navigateTo('ask-ai')}
              >
                <span className="card-icon green">
                  <Sparkles size={22} />
                </span>
                <strong>Ask AI</strong>
                <span>
                  Get answers grounded in your learning material.
                </span>
              </button>
            </div>
          </div>
        )

      
      
case 'library':
  return (
    <div className="page-content library-page">

      {/* Library header */}
      <section className="library-hero">
        <div className="library-hero-content">
          <div className="library-eyebrow">
            <Sparkles size={14} />
            YOUR PERSONAL READING SPACE
          </div>

          <h1>My Library</h1>

          <p>
            Your knowledge collection, organized in one place.
            Discover your books and continue learning with AI.
          </p>
        </div>
        <PDFIngestion
  onIngested={() => {
    setLibraryRefreshKey((current) => current + 1)
  }}
/>

        <div className="library-hero-icon">
          <Library size={32} strokeWidth={1.6} />
        </div>
      </section>

      {/* Loading */}
      {booksLoading && (
        <div className="library-status">
          <div className="library-spinner" />
          <span>Loading your library...</span>
        </div>
      )}

      {/* Error */}
      {!booksLoading && booksError && (
        <div className="library-error">
          <div className="library-status-icon">
            <FileText size={24} />
          </div>

          <h2>Unable to load your books</h2>
          <p>{booksError}</p>

          <button
            type="button"
            className="primary-button"
            onClick={() => window.location.reload()}
          >
            Try again
          </button>
        </div>
      )}

      {/* Empty library */}
      {!booksLoading && !booksError && books.length === 0 && (
        <div className="library-empty">
          <div className="library-empty-icon">
            <Library size={32} />
          </div>

          <h2>Your library is waiting</h2>

          <p>
            No books are currently available. Upload a PDF or
            import one from an approved file path to get started.
          </p>
        </div>
      )}
      
      {deleteError && (
  <div className="library-error">
    <p>{deleteError}</p>
    <button
      type="button"
      onClick={() => setDeleteError('')}
    >
      Dismiss
    </button>
  </div>
)}

      {/* Library content */}
      {!booksLoading && !booksError && books.length > 0 && (
        <>
          {/* Statistics */}
          <section className="library-overview">

            <div className="library-overview-card">
              <div className="library-overview-icon purple">
                <Library size={20} />
              </div>

              <div>
                <span>Total books</span>
                <strong>{books.length.toLocaleString()}</strong>
                <small>Books in your collection</small>
              </div>
            </div>

            <div className="library-overview-card">
              <div className="library-overview-icon blue">
                <BookOpen size={20} />
              </div>

              <div>
                <span>Total pages</span>
                <strong>
                  {totalLibraryPages.toLocaleString()}
                </strong>
                <small>Pages across your books</small>
              </div>
            </div>

            <div className="library-overview-card">
              <div className="library-overview-icon green">
                <FileText size={20} />
              </div>

              <div>
                <span>File format</span>
                <strong>PDF</strong>
                <small>Your digital reading collection</small>
              </div>
            </div>

          </section>

          {/* Collection heading */}
          <section className="library-collection-section">

            <div className="library-collection-header">
              <div>
                <span className="library-section-label">
                  YOUR COLLECTION
                </span>

                <h2>Explore your books</h2>

                <p>
                  Select a book to open it in your reading workspace.
                </p>
              </div>

              <div className="library-total-badge">
                <Library size={15} />
                {books.length} {books.length === 1 ? 'Book' : 'Books'}
              </div>
            </div>

            {/* Search and sort */}
            <div className="library-toolbar">

              <div className="library-search-box">
                <Search size={18} />

                <input
                  type="text"
                  value={librarySearch}
                  onChange={(event) =>
                    setLibrarySearch(event.target.value)
                  }
                  placeholder="Search your books..."
                  aria-label="Search books"
                />

                {librarySearch && (
                  <button
                    type="button"
                    className="library-clear-search"
                    onClick={() => setLibrarySearch('')}
                    aria-label="Clear search"
                  >
                    <X size={16} />
                  </button>
                )}
              </div>

              <div className="library-sort-box">
                <ArrowUpDown size={16} />

                <select
                  value={librarySort}
                  onChange={(event) =>
                    setLibrarySort(event.target.value)
                  }
                  aria-label="Sort books"
                >
                  <option value="title-asc">Title: A to Z</option>
                  <option value="title-desc">Title: Z to A</option>
                  <option value="pages-desc">Most pages</option>
                  <option value="pages-asc">Fewest pages</option>
                </select>
              </div>

            </div>

            {/* Book grid */}
            {filteredBooks.length > 0 ? (
              <div className="library-book-grid">

                {filteredBooks.map((book) => (
                  <article
                    className="library-book-card"
                    key={book.book_id}
                  >

                    <div className="library-card-cover">
                      <BookCover
                        bookId={book.book_id}
                        title={book.filename.replace(/\.pdf$/i, '')}
                      />
                    </div>

                    <div className="library-book-details">

                      <div className="library-book-information">
                        <span className="library-book-type">
                          <FileText size={13} />
                          PDF DOCUMENT
                        </span>

                        <h3 title={book.filename.replace(/\.pdf$/i, '')}>
                          {book.filename.replace(/\.pdf$/i, '')}
                        </h3>
                      </div>

                      <div className="library-book-meta">
                        <span>
                          <BookOpen size={15} />

                          {book.page_count > 0
                            ? `${book.page_count.toLocaleString()} pages`
                            : 'Page count unavailable'}
                        </span>

                        <span className="library-digital-label">
                          Digital book
                        </span>
                      </div>

                      <div className="library-book-actions">
  <button
    type="button"
    className="library-read-button"
    onClick={() => openBook(book)}
  >
    <span>Read book</span>
    <BookOpen size={17} />
  </button>

  <button
    type="button"
    className="library-delete-button"
    onClick={() => handleDeleteBook(book)}
    disabled={deletingBookId === book.book_id}
    title={`Delete ${book.filename}`}
    aria-label={`Delete ${book.filename}`}
  >
    {deletingBookId === book.book_id ? (
      <span className="delete-spinner" />
    ) : (
      <Trash2 size={18} />
    )}
  </button>
</div>

                    </div>
                  </article>
                ))}

              </div>
            ) : (
              <div className="library-no-results">
                <Search size={27} />

                <h3>No matching books found</h3>

                <p>
                  Try another title or clear your search.
                </p>

                <button
                  type="button"
                  onClick={() => setLibrarySearch('')}
                >
                  Clear search
                </button>
              </div>
            )}

          </section>
        </>
      )}

    </div>
  )


      case 'reader':
        if (!selectedBook) {
          return (
            <div className="coming-soon">
              <div className="coming-icon">
                <BookOpen size={30} />
              </div>
              <h2>No book selected</h2>
              <p>Choose a book from My Library to start reading.</p>
              <button
                type="button"
                className="reader-back-button"
                onClick={() => navigateTo('library')}
              >
                Open My Library
              </button>
            </div>
          )
        }

        return (
          <>
            {readerReturnPage === 'cross-book' && (
              <div className="reader-navigation">
                <button
                  type="button"
                  className="reader-back-button"
                  onClick={() => {
                    setReaderReturnPage(null)
                    navigateTo('cross-book')
                  }}
                >
                  <GitCompareArrows size={16} />
                  Back to Cross-Book Intelligence
                </button>
              </div>
            )}

            <div className="reader-workspace">
              <section className="reader-main">
                <PDFReader
                key={bookId}
                bookId={bookId}
                annotationIdToRevisit={annotationIdToRevisit}
                fileUrl={fileUrl}
                title={bookTitle}
                currentPage={currentPage}
                onPageChange={setCurrentPage}
                onPassageAction={handlePassageAction}
                onSaveAnnotation={handleSaveAnnotation}
                />
              </section>

              <section className="reader-ai">
              <AIAssistant
                key={bookId}
                bookId={bookId}
                bookTitle={bookTitle}
                onSourceClick={setCurrentPage}
                selectedRequest={selectedRequest}
              />
              </section>
            </div>
          </>
        )

      case 'ask-ai':
        if (!selectedBook) {
          return (
            <div className="coming-soon">
              <div className="coming-icon">
                <Sparkles size={30} />
              </div>
              <h2>Select a book first</h2>
              <p>
                Choose a book from your library before asking questions.
              </p>
              <button
                className="primary-button"
                onClick={() => navigateTo('library')}
              >
                Open My Library
              </button>
            </div>
          )
        }

        return (
          <div className="standalone-assistant">
            <AIAssistant
              key={bookId}
              bookId={bookId}
              bookTitle={bookTitle}
              onSourceClick={(page) => {
                setCurrentPage(page)
                navigateTo('reader')
              }}
              selectedRequest={null}
            />
          </div>
        )

      case 'knowledge':
        return <MyKnowledge
  books={books}
  onOpenAnnotation={openAnnotation}
/>

      case 'graph':
        return <KnowledgeGraph />

      case 'memory':
        return (
          <MemoryInsights
              books={books}
              onOpenAnnotation={openAnnotation}
          />
        )

      case 'cross-book':
        return null

      
    }
  }

  return (
    <div
      className={`app-layout ${
        activePage === 'reader' ? 'reader-active' : ''
      }`}
    >
      {sidebarOpen && (
        <button
          className="sidebar-overlay visible"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`app-sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Brain size={22} />
          </div>

          <div className="brand-text">
            <strong>
              ReadMind <span>AI</span>
            </strong>
            <small>PERSONAL LEARNING SPACE</small>
          </div>

          <button
            className="mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={19} />
          </button>
        </div>

        <nav className="sidebar-navigation">
          {navigation.map((group) => (
            <div className="nav-group" key={group.section}>
              <span className="nav-section-label">
                {group.section}
              </span>

              {group.items.map((item) => {
                const Icon = item.icon
                const isActive = activePage === item.id

                return (
                  <button
                    key={item.id}
                    className={`nav-item ${isActive ? 'active' : ''}`}
                    onClick={() => {
                      if (item.id === 'reader' && !selectedBook) {
                        navigateTo('library')
                      } else {
                        navigateTo(item.id as Page)
                      }
                    }}
                  >
                    <Icon size={18} strokeWidth={1.8} />
                    <span>{item.label}</span>
                  </button>
                )
              })}
            </div>
          ))}
        </nav>

        
      </aside>

      <main className="app-main">
        <header className="main-topbar">
          <div className="topbar-left">
            <button
              className="mobile-menu"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={21} />
            </button>

            <div className="breadcrumb">
              <strong>{pageTitles[activePage]}</strong>
            </div>
          </div>

          <div className="topbar-actions">
            <div className="topbar-profile">N</div>
          </div>
        </header>

        <div className="main-content">
          {renderPage()}

          <div
            style={{
              display: activePage === 'cross-book' ? 'block' : 'none'
            }}
          >
           <CrossBookIntelligence
             books={books}
             onOpenAnnotation={openAnnotation}
           />
          </div>
       </div>
      </main>
    </div>
  )
}

export default App
