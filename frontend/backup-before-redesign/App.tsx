import { useState } from 'react'
import PDFReader from './components/reader/PDFReader'
import type {
  ReadingAction,
  SelectedPassage
} from './components/reader/PDFReader'
import AIAssistant from './components/assistant/AIAssistant'
import './App.css'

export interface SelectedRequest {
  id: number
  passage: SelectedPassage
  action: ReadingAction
}

function App() {
  const bookId = '3b1f5d4c-c23b-4749-92d8-f1bf560ea341'
  const bookTitle = 'Introduction to Machine Learning with Python'
  const [currentPage, setCurrentPage] = useState(1)
  const [selectedRequest, setSelectedRequest] =
    useState<SelectedRequest | null>(null)

  const fileUrl = `http://127.0.0.1:8000/books/${bookId}/file`

  const handlePassageAction = (
    passage: SelectedPassage,
    action: ReadingAction
  ) => {
    setSelectedRequest({ id: Date.now(), passage, action })
  }

  return (
    <main className="app-shell">
      <header className="app-topbar">
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">✳</div>
          <div className="brand-copy">
            <strong>ReadMind <span>AI</span></strong>
            <small>INTELLIGENT READING SPACE</small>
          </div>
        </div>

        <div className="topbar-book">
          <span className="topbar-book-label">NOW READING</span>
          <strong>{bookTitle}</strong>
        </div>

        <div className="topbar-status">
          <span className="status-indicator" />
          <span>AI connected</span>
        </div>
      </header>

      <div className="reading-workspace">
        <section className="workspace-reader">
          <PDFReader
            fileUrl={fileUrl}
            title={bookTitle}
            currentPage={currentPage}
            onPageChange={setCurrentPage}
            onPassageAction={handlePassageAction}
          />
        </section>

        <section className="workspace-assistant">
          <AIAssistant
            bookId={bookId}
            bookTitle={bookTitle}
            onSourceClick={setCurrentPage}
            selectedRequest={selectedRequest}
          />
        </section>
      </div>
    </main>
  )
}

export default App
