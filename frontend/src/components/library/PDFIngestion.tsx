
import { useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import {
  Upload,
  FolderOpen,
  FileText,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Sparkles
} from 'lucide-react'

interface PDFIngestionProps {
  onIngested: () => void
}

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

type IngestionMode = 'upload' | 'path'

function PDFIngestion({ onIngested }: PDFIngestionProps) {
  const [mode, setMode] = useState<IngestionMode>('upload')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [filePath, setFilePath] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const fileInputRef = useRef<HTMLInputElement>(null)

  const resetMessages = () => {
    setMessage('')
    setError('')
  }

  const handleFileChange = (
    event: ChangeEvent<HTMLInputElement>
  ) => {
    resetMessages()

    const file = event.target.files?.[0]

    if (!file) {
      setSelectedFile(null)
      return
    }

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setSelectedFile(null)
      setError('Please select a PDF file.')
      event.target.value = ''
      return
    }

    if (file.size > 100 * 1024 * 1024) {
      setSelectedFile(null)
      setError('PDF size must not exceed 100 MB.')
      event.target.value = ''
      return
    }

    setSelectedFile(file)
  }

  const handleUpload = async () => {
    if (!selectedFile) {
      setError('Please select a PDF file first.')
      return
    }

    resetMessages()
    setLoading(true)

    try {
      const formData = new FormData()
      formData.append('file', selectedFile)

      const response = await fetch(`${API_BASE_URL}/books/upload`, {
        method: 'POST',
        body: formData
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to upload PDF.')
      }

      setMessage(
        `${data.filename} was successfully processed and indexed. ${data.total_chunks} chunks created.`
      )

      setSelectedFile(null)

      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }

      onIngested()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'PDF upload failed.'
      )
    } finally {
      setLoading(false)
    }
  }

  const handlePathImport = async () => {
    if (!filePath.trim()) {
      setError('Please enter a PDF file path.')
      return
    }

    resetMessages()
    setLoading(true)

    try {
      const response = await fetch(`${API_BASE_URL}/books/import-path`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          file_path: filePath.trim()
        })
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to import PDF from path.')
      }

      setMessage(
        `${data.filename} was successfully imported and indexed. ${data.total_chunks} chunks created.`
      )

      setFilePath('')
      onIngested()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'PDF import failed.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="pdf-ingestion">
      <div className="pdf-ingestion-header">
        <div className="pdf-ingestion-heading">
          <div className="pdf-ingestion-icon">
            <Sparkles size={20} />
          </div>

          <div>
            <span className="pdf-ingestion-eyebrow">
              EXPAND YOUR KNOWLEDGE
            </span>

            <h2>Add a new book</h2>

            <p>
              Bring your PDFs into ReadMind AI and make them part of
              your searchable knowledge library.
            </p>
          </div>
        </div>
      </div>

      <div className="pdf-ingestion-tabs">
        <button
          type="button"
          className={mode === 'upload' ? 'active' : ''}
          onClick={() => {
            setMode('upload')
            resetMessages()
          }}
          disabled={loading}
        >
          <Upload size={16} />
          Upload PDF
        </button>

        <button
          type="button"
          className={mode === 'path' ? 'active' : ''}
          onClick={() => {
            setMode('path')
            resetMessages()
          }}
          disabled={loading}
        >
          <FolderOpen size={16} />
          Import from path
        </button>
      </div>

      {mode === 'upload' ? (
        <div className="pdf-upload-content">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            onChange={handleFileChange}
            hidden
            disabled={loading}
          />

          <button
            type="button"
            className="pdf-dropzone"
            onClick={() => fileInputRef.current?.click()}
            disabled={loading}
          >
            <div className="pdf-dropzone-icon">
              <Upload size={25} />
            </div>

            <strong>
              {selectedFile
                ? selectedFile.name
                : 'Choose a PDF from your computer'}
            </strong>

            <span>
              {selectedFile
                ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB`
                : 'Click to browse and select a PDF'}
            </span>

            <small>PDF format · Maximum file size 100 MB</small>
          </button>

          <button
            type="button"
            className="pdf-ingestion-submit"
            onClick={handleUpload}
            disabled={loading || !selectedFile}
          >
            {loading ? (
              <>
                <Loader2 size={17} className="pdf-ingestion-spinner" />
                Processing PDF...
              </>
            ) : (
              <>
                <Upload size={17} />
                Upload and process
              </>
            )}
          </button>
        </div>
      ) : (
        <div className="pdf-path-content">
          <label htmlFor="pdf-file-path">
            PDF file path
          </label>

          <div className="pdf-path-input-wrapper">
            <FileText size={18} />

            <input
              id="pdf-file-path"
              type="text"
              value={filePath}
              onChange={(event) => {
                setFilePath(event.target.value)
                resetMessages()
              }}
              placeholder="D:\Books\MachineLearning.pdf"
              disabled={loading}
            />
          </div>

          <p className="pdf-path-help">
            Enter the full path to a PDF accessible by the backend.
            The directory must be configured in your approved import folders.
          </p>

          <button
            type="button"
            className="pdf-ingestion-submit"
            onClick={handlePathImport}
            disabled={loading || !filePath.trim()}
          >
            {loading ? (
              <>
                <Loader2 size={17} className="pdf-ingestion-spinner" />
                Importing PDF...
              </>
            ) : (
              <>
                <FolderOpen size={17} />
                Import and process
              </>
            )}
          </button>
        </div>
      )}

      {error && (
        <div className="pdf-ingestion-message error">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {message && (
        <div className="pdf-ingestion-message success">
          <CheckCircle2 size={17} />
          <span>{message}</span>
        </div>
      )}

      <div className="pdf-ingestion-process">
        <span>Automatic processing</span>
        <div>
          <span>Text extraction</span>
          <span>Chunking</span>
          <span>Embeddings</span>
          <span>ChromaDB indexing</span>
        </div>
      </div>
    </section>
  )
}

export default PDFIngestion
