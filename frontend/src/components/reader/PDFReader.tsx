
import {
  useCallback,
  useEffect,
  useRef,
  useState
} from 'react'

import { Document, Page, pdfjs } from 'react-pdf'
import type { PDFDocumentProxy } from 'pdfjs-dist'

import { knowledgeApi } from '../../services/knowledgeApi'
import type { Annotation } from '../../services/knowledgeApi'

import './PDFReader.css'
import 'react-pdf/dist/Page/TextLayer.css'
import 'react-pdf/dist/Page/AnnotationLayer.css'



pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString()

export type ReadingAction =
  | 'explain'
  | 'simplify'
  | 'summarize'
  | 'examples'

export type AnnotationType =
  | 'highlight'
  | 'note'
  | 'bookmark'

export type AnnotationVisibility =
  | 'private'
  | 'public'

export interface SelectedPassage {
  text: string
  page: number
}

export interface NewAnnotation {
  annotation_type: AnnotationType
  content: string
  page_number: number
  visibility: AnnotationVisibility
  highlight_color?: string
}

interface PDFReaderProps {
  bookId: string
  fileUrl: string
  title: string
  initialPage?: number
  currentPage?: number
  annotationIdToRevisit?: string | null
  onPageChange?: (page: number) => void
  onPassageAction?: (
    passage: SelectedPassage,
    action: ReadingAction
  ) => void
  onSaveAnnotation?: (
    annotation: NewAnnotation
  ) => Promise<void>
}

const HIGHLIGHT_COLORS = [
  { name: 'Yellow', value: '#fff176' },
  { name: 'Green', value: '#a5e6b0' },
  { name: 'Blue', value: '#a8d8ff' },
  { name: 'Pink', value: '#ffb6d5' },
  { name: 'Purple', value: '#d8b4fe' },
  { name: 'Orange', value: '#ffd09b' },
  { name: 'Red', value: '#ffaaaa' }
]

const HIGHLIGHT_NAMES: Record<string, string> = {
  '#fff176': 'readmind-yellow',
  '#a5e6b0': 'readmind-green',
  '#a8d8ff': 'readmind-blue',
  '#ffb6d5': 'readmind-pink',
  '#d8b4fe': 'readmind-purple',
  '#ffd09b': 'readmind-orange',
  '#ffaaaa': 'readmind-red'
}

const HIGHLIGHT_STYLE_ID = 'readmind-saved-highlight-styles'

const HIGHLIGHT_STYLE = `
  ::highlight(readmind-yellow) {
    background-color: rgba(255, 241, 118, 0.78);
  }

  ::highlight(readmind-green) {
    background-color: rgba(165, 230, 176, 0.78);
  }

  ::highlight(readmind-blue) {
    background-color: rgba(168, 216, 255, 0.78);
  }

  ::highlight(readmind-pink) {
    background-color: rgba(255, 182, 213, 0.78);
  }

  ::highlight(readmind-purple) {
    background-color: rgba(216, 180, 254, 0.78);
  }

  ::highlight(readmind-orange) {
    background-color: rgba(255, 208, 155, 0.78);
  }

  ::highlight(readmind-red) {
    background-color: rgba(255, 170, 170, 0.78);
  }
`

const HIGHLIGHT_REGISTRY_NAMES = Object.values(HIGHLIGHT_NAMES)



type HighlightApiWindow = Window & {
  CSS?: {
    highlights?: {
      set: (name: string, value: unknown) => void
      delete: (name: string) => void
    }
  }
  Highlight?: new (...ranges: Range[]) => unknown
}



function installHighlightStyles(): void {
  if (document.getElementById(HIGHLIGHT_STYLE_ID)) {
    return
  }

  const style = document.createElement('style')
  style.id = HIGHLIGHT_STYLE_ID
  style.textContent = HIGHLIGHT_STYLE

  document.head.appendChild(style)
}

/**
 * Finds saved text in the PDF.js text layer and maps the match
 * back to its original text nodes.
 */



function findTextRange(
  root: HTMLElement,
  savedText: string
): Range | null {
  type CharacterPosition = {
    node: Text
    offset: number
  }

  // Remove whitespace and line-break hyphens for matching.
  // Example: "classifica- tion" becomes "classification".
  const compactText = (value: string): string =>
    value
      .normalize('NFKC')
      .toLowerCase()
      .replace(/[\s\u00a0\u00ad\-‐‑]/g, '')

  const walker = document.createTreeWalker(
    root,
    NodeFilter.SHOW_TEXT
  )

  let pdfText = ''
  const positions: CharacterPosition[] = []

  let current: Node | null

  while ((current = walker.nextNode())) {
    const node = current as Text
    const value = node.textContent || ''

    for (let offset = 0; offset < value.length; offset++) {
      const originalCharacter = value[offset]
      const normalizedCharacter =
        originalCharacter.normalize('NFKC').toLowerCase()

      for (const character of normalizedCharacter) {
        // Ignore spaces, line breaks and PDF line-end hyphens.
        if (/[\s\u00a0\u00ad\-‐‑]/.test(character)) {
          continue
        }

        pdfText += character
        positions.push({ node, offset })
      }
    }
  }

  const query = compactText(savedText)

  if (!query) return null

  const startIndex = pdfText.indexOf(query)

  if (startIndex === -1) {
    console.warn('ReadMind: Text matching failed', {
      savedText: query.slice(0, 150),
      pdfText: pdfText.slice(0, 300),
      savedLength: query.length,
      pdfLength: pdfText.length
    })

    return null
  }

  const start = positions[startIndex]
  const end = positions[startIndex + query.length - 1]

  if (!start || !end) return null

  try {
    const range = document.createRange()

    range.setStart(start.node, start.offset)
    range.setEnd(end.node, end.offset + 1)

    return range
  } catch (error) {
    console.error(
      'ReadMind: Unable to create highlight range',
      error
    )

    return null
  }
}


function PDFReader({
  bookId,
  fileUrl,
  title,
  annotationIdToRevisit,
  initialPage = 1,
  currentPage,
  onPageChange,
  onPassageAction,
  onSaveAnnotation
}: PDFReaderProps) {

  const containerRef = useRef<HTMLDivElement>(null)
  const revisitedAnnotationRef = useRef<string | null>(null)

  const [savedHighlights, setSavedHighlights] =
    useState<Annotation[]>([])

  const [numPages, setNumPages] = useState(0)

  const [internalPageNumber, setInternalPageNumber] =
    useState(initialPage)

  const [areaSize, setAreaSize] = useState({
    width: 0,
    height: 0
  })

  const [pageDimensions, setPageDimensions] =
    useState({
      width: 0,
      height: 0
    })

  const [pdfDocument, setPdfDocument] =
    useState<PDFDocumentProxy | null>(null)

  const [scale, setScale] = useState(1)

  const [pageDraft, setPageDraft] = useState(
    String(currentPage ?? initialPage)
  )

  const [error, setError] = useState('')

  const [selection, setSelection] = useState<{
    text: string
    page: number
    top: number
    left: number
  } | null>(null)

  const [annotationType, setAnnotationType] =
    useState<AnnotationType | null>(null)

  const [noteText, setNoteText] = useState('')

  const [visibility, setVisibility] =
    useState<AnnotationVisibility>('private')

  const [highlightColor, setHighlightColor] =
    useState(HIGHLIGHT_COLORS[0].value)

  const [isSaving, setIsSaving] = useState(false)

  const [saveError, setSaveError] = useState('')

  const pageNumber =
    currentPage ?? internalPageNumber
  
  // --------------------------------------------------
// RECORD SAVED ANNOTATION REVISIT
// --------------------------------------------------

useEffect(() => {
  if (!annotationIdToRevisit) return

  // Prevent duplicate API calls for the same annotation.
  if (revisitedAnnotationRef.current === annotationIdToRevisit) {
    return
  }

  revisitedAnnotationRef.current = annotationIdToRevisit

  const recordRevisit = async () => {
    try {
      await knowledgeApi.recordRevisit(annotationIdToRevisit)

      console.log(
        'ReadMind: Annotation revisit recorded:',
        annotationIdToRevisit
      )
    } catch (error) {
      revisitedAnnotationRef.current = null

      console.error(
        'Unable to record annotation revisit:',
        error
      )
    }
  }

  void recordRevisit()
}, [annotationIdToRevisit])
  // --------------------------------------------------
  // LOAD SAVED HIGHLIGHTS FOR THE SELECTED BOOK
  // --------------------------------------------------

  useEffect(() => {
    let cancelled = false

    const loadSavedHighlights = async () => {
      if (!bookId) {
        setSavedHighlights([])
        return
      }

      try {
        
        const response =
           await knowledgeApi.getAnnotations(bookId)

// DEBUG: Check saved highlight details
        console.log(
           'SAVED HIGHLIGHTS:',
           (response.result || [])
             .filter(
               (item) => item.annotation_type === 'highlight'
              )
             .map((item) => ({
                text: item.content,
                page: item.page_number,
                color: item.highlight_color,
              }))
         )

if (cancelled) return
        if (cancelled) return

        setSavedHighlights(
          (response.result || []).filter(
            (annotation: Annotation) =>
              annotation.annotation_type === 'highlight' &&
              annotation.page_number !== null &&
              Boolean(annotation.highlight_color)
          )
        )

      } catch (loadError) {
        console.error(
          'Unable to load saved PDF highlights:',
          loadError
        )

        if (!cancelled) {
          setSavedHighlights([])
        }
      }
    }

    void loadSavedHighlights()

    return () => {
      cancelled = true
    }
  }, [bookId])

  // --------------------------------------------------
  // APPLY SAVED HIGHLIGHTS TO THE PDF TEXT LAYER
  // --------------------------------------------------

  
const applySavedHighlights = useCallback(() => {
  const container = containerRef.current

  if (!container) return

  const textLayer = container.querySelector<HTMLElement>(
    `.react-pdf__Page[data-page-number="${pageNumber}"] .textLayer`
  )

  if (!textLayer) {
    console.log('ReadMind: PDF text layer not ready')
    return
  }

  const pageHighlights = savedHighlights.filter(
    annotation =>
      Number(annotation.page_number) === Number(pageNumber) &&
      annotation.annotation_type === 'highlight'
  )

  console.warn('ReadMind highlight check:', {
  bookId,
  currentPage: pageNumber,
  savedHighlights: savedHighlights.length,
  matchingPageHighlights: pageHighlights.length,
  details: pageHighlights.map(annotation => ({
    page: annotation.page_number,
    text: annotation.content,
    color: annotation.highlight_color
  }))
})

  console.log('ReadMind: Highlights for current page', {
    bookId,
    pageNumber,
    total: pageHighlights.length,
    highlights: pageHighlights.map(item => ({
      text: item.content,
      color: item.highlight_color
    }))
  })

  const highlightWindow = window as HighlightApiWindow
  const registry = highlightWindow.CSS?.highlights
  const HighlightConstructor = highlightWindow.Highlight

  if (!registry || !HighlightConstructor) {
    console.error('ReadMind: Browser Highlight API unavailable')
    return
  }

  HIGHLIGHT_REGISTRY_NAMES.forEach(name => {
    registry.delete(name)
  })

  const rangesByColor = new Map<string, Range[]>()

  pageHighlights.forEach(annotation => {
    const color = (annotation.highlight_color || '')
      .trim()
      .toLowerCase()

    const highlightName = HIGHLIGHT_NAMES[color]

    if (!highlightName || !annotation.content?.trim()) {
      console.warn('ReadMind: Invalid highlight data', annotation)
      return
    }

    const range = findTextRange(
      textLayer,
      annotation.content
    )

    if (!range) {
      console.warn(
        'ReadMind: Saved text was not found on page',
        pageNumber,
        annotation.content
      )
      return
    }

    const ranges = rangesByColor.get(highlightName) || []
    ranges.push(range)
    rangesByColor.set(highlightName, ranges)
  })

  rangesByColor.forEach((ranges, name) => {
    const highlight = new HighlightConstructor(...ranges)
    registry.set(name, highlight)
  })

  console.log(
    'ReadMind: Successfully rendered highlight groups',
    Array.from(rangesByColor.keys())
  )

}, [bookId, pageNumber, savedHighlights])

  // --------------------------------------------------
  // OBSERVE PDF TEXT LAYER CHANGES
  // --------------------------------------------------

  useEffect(() => {

    const container = containerRef.current

    if (!container) return

    installHighlightStyles()

    const observer = new MutationObserver(() => {
      applySavedHighlights()
    })

    observer.observe(container, {
      childList: true,
      subtree: true
    })

    applySavedHighlights()

    return () => {
      observer.disconnect()

      const registry =
        (window as HighlightApiWindow).CSS?.highlights

      HIGHLIGHT_REGISTRY_NAMES.forEach(name => {
        registry?.delete(name)
      })
    }

  }, [applySavedHighlights, fileUrl, scale])

  // --------------------------------------------------
  // PAGE INPUT SYNCHRONIZATION
  // --------------------------------------------------

  useEffect(() => {
    setPageDraft(String(pageNumber))
  }, [pageNumber])

  // --------------------------------------------------
  // READER CONTAINER SIZE
  // --------------------------------------------------

  useEffect(() => {

    const container = containerRef.current

    if (!container) return

    const observer = new ResizeObserver(([entry]) => {

      setAreaSize({
        width: entry.contentRect.width,
        height: entry.contentRect.height
      })

    })

    observer.observe(container)

    return () => observer.disconnect()

  }, [])

  // --------------------------------------------------
  // PDF PAGE DIMENSIONS
  // --------------------------------------------------

  useEffect(() => {

    let cancelled = false

    const loadPageDimensions = async () => {

      if (!pdfDocument || !pageNumber) return

      try {

        const page =
          await pdfDocument.getPage(pageNumber)

        const viewport =
          page.getViewport({ scale: 1 })

        if (!cancelled) {

          setPageDimensions({
            width: viewport.width,
            height: viewport.height
          })

        }

      } catch (dimensionError) {

        console.error(
          'Unable to calculate PDF page dimensions:',
          dimensionError
        )

      }
    }

    void loadPageDimensions()

    return () => {
      cancelled = true
    }

  }, [pdfDocument, pageNumber])

  const fitScale =
    pageDimensions.width > 0 && areaSize.width > 0
      ? Math.min(
          1,
          Math.max(1, areaSize.width - 48) /
            pageDimensions.width
        )
      : 1

  const renderedPageWidth =
    pageDimensions.width * fitScale * scale

  // --------------------------------------------------
  // PDF LOAD SUCCESS
  // --------------------------------------------------

  const handleLoadSuccess = async (
    pdf: PDFDocumentProxy
  ) => {

    setPdfDocument(pdf)

    setNumPages(pdf.numPages)

    if (currentPage === undefined) {
      setInternalPageNumber(initialPage)
    }

    setError('')

    try {

      const page =
        await pdf.getPage(pageNumber)

      const textContent =
        await page.getTextContent()

      console.info(
        `ReadMind PDF loaded: ${pdf.numPages} pages; ${textContent.items.length} text items on page ${pageNumber}.`
      )

    } catch (loadError) {

      console.warn(
        'PDF text extraction diagnostic failed:',
        loadError
      )

    }
  }

  const handleLoadError = (err: Error) => {

    console.error('PDF loading error:', err)

    setError(
      err.message || 'Unable to load PDF.'
    )

    setNumPages(0)
  }

  // --------------------------------------------------
  // PAGE NAVIGATION
  // --------------------------------------------------

  const changePage = (nextPage: number) => {

    if (
      !Number.isFinite(nextPage) ||
      nextPage < 1 ||
      nextPage > numPages
    ) {
      return
    }

    closeSelection()

    setPageDraft(String(nextPage))

    if (currentPage === undefined) {
      setInternalPageNumber(nextPage)
    }

    onPageChange?.(nextPage)
  }

  const commitPageDraft = () => {

    const requestedPage =
      Number.parseInt(pageDraft, 10)

    if (!Number.isFinite(requestedPage)) {
      setPageDraft(String(pageNumber))
      return
    }

    changePage(
      Math.min(
        numPages || requestedPage,
        Math.max(1, requestedPage)
      )
    )
  }

  // --------------------------------------------------
  // SELECTION HANDLING
  // --------------------------------------------------

  const closeSelection = () => {

    setSelection(null)

    setAnnotationType(null)

    setNoteText('')

    setSaveError('')

    window.getSelection()?.removeAllRanges()
  }

  const handleTextSelection = () => {

    const selected = window.getSelection()

    const container = containerRef.current

    if (
      !selected ||
      selected.isCollapsed ||
      !container
    ) {
      return
    }

    const text = selected.toString().trim()

    if (!text || text.length < 3) {
      setSelection(null)
      return
    }

    const anchorNode = selected.anchorNode

    const focusNode = selected.focusNode

    if (
      !anchorNode ||
      !focusNode ||
      !container.contains(anchorNode) ||
      !container.contains(focusNode)
    ) {
      setSelection(null)
      return
    }

    const rect =
      selected.getRangeAt(0).getBoundingClientRect()

    if (!rect.width || !rect.height) return

    const toolbarWidth = 440

    setSelection({
      text: text.slice(0, 4000),
      page: pageNumber,
      top: Math.max(10, rect.top - 58),
      left: Math.max(
        10,
        Math.min(
          rect.left,
          window.innerWidth - toolbarWidth - 10
        )
      )
    })
  }

  // --------------------------------------------------
  // AI PASSAGE ACTIONS
  // --------------------------------------------------

  const handlePassageAction = (
    action: ReadingAction
  ) => {

    if (!selection) return

    onPassageAction?.(
      {
        text: selection.text,
        page: selection.page
      },
      action
    )

    closeSelection()
  }

  // --------------------------------------------------
  // ANNOTATION EDITOR
  // --------------------------------------------------

  const openAnnotationEditor = (
    type: AnnotationType
  ) => {

    setAnnotationType(type)

    setNoteText('')

    setVisibility('private')

    setSaveError('')
  }

  // --------------------------------------------------
  // SAVE ANNOTATION
  // --------------------------------------------------

  const saveAnnotation = async () => {

    if (!selection || !annotationType) return

    if (!onSaveAnnotation) {

      setSaveError(
        'Annotation saving is not connected yet.'
      )

      return
    }

    const content =
      annotationType === 'note'
        ? noteText.trim()
        : selection.text

    if (!content) {

      setSaveError(
        'Please enter a note before saving.'
      )

      return
    }

    setIsSaving(true)

    setSaveError('')

    try {

      await onSaveAnnotation({
        annotation_type: annotationType,
        content,
        page_number: selection.page,
        visibility,

        ...(annotationType === 'highlight'
          ? { highlight_color: highlightColor }
          : {})
      })

      // Retrieve the newly saved highlight so it appears
      // immediately without reopening the book.

      if (
        annotationType === 'highlight' &&
        bookId
      ) {

        const response =
          await knowledgeApi.getAnnotations(bookId)

        setSavedHighlights(
          (response.result || []).filter(
            (annotation: Annotation) =>
              annotation.annotation_type === 'highlight' &&
              annotation.page_number !== null &&
              Boolean(annotation.highlight_color)
          )
        )
      }

      closeSelection()

    } catch (err) {

      setSaveError(
        err instanceof Error
          ? err.message
          : 'Unable to save this annotation.'
      )

    } finally {

      setIsSaving(false)

    }
  }

  // --------------------------------------------------
  // ESCAPE KEY
  // --------------------------------------------------

  useEffect(() => {

    const closeToolbar = (
      event: KeyboardEvent
    ) => {

      if (event.key === 'Escape') {
        closeSelection()
      }

    }

    window.addEventListener(
      'keydown',
      closeToolbar
    )

    return () => {
      window.removeEventListener(
        'keydown',
        closeToolbar
      )
    }

  }, [])

  // --------------------------------------------------
  // RENDER
  // --------------------------------------------------

  return (
    <section className="pdf-reader">

      <header className="reader-header">

        <div className="reader-title-group">

          <div
            className="reader-file-icon"
            aria-hidden="true"
          >

            <svg viewBox="0 0 24 24" fill="none">

              <path d="M6.5 3.75h7l4 4v12.5H6.5a2 2 0 0 1-2-2V5.75a2 2 0 0 1 2-2Z" />

              <path d="M13.5 3.9v4h4M8 12h8M8 15.5h8" />

            </svg>

          </div>

          <div className="reader-title-copy">

            <span className="reader-eyebrow">
              YOUR READING DESK
            </span>

            <h1>{title}</h1>

            <p>
              Read, understand and explore with your AI companion.
            </p>

          </div>

        </div>

        <a
          className="reader-open-link"
          href={fileUrl}
          target="_blank"
          rel="noreferrer"
        >
          <span aria-hidden="true">↗</span>
          Open original
        </a>

      </header>

      <div className="reader-toolbar">

        <div className="toolbar-group page-controls">

          <button
            className="tool-icon-button"
            onClick={() => changePage(pageNumber - 1)}
            disabled={pageNumber <= 1}
            aria-label="Previous page"
            title="Previous page"
          >
            ‹
          </button>

          <label className="page-input-wrap">

            <input
              aria-label="Current page"
              type="number"
              min={1}
              max={numPages || undefined}
              value={pageDraft}
              onChange={event =>
                setPageDraft(event.target.value)
              }
              onBlur={commitPageDraft}
              onKeyDown={event => {

                if (event.key === 'Enter') {
                  commitPageDraft()
                  event.currentTarget.blur()
                }

              }}
            />

            <span>
              / {numPages || '—'}
            </span>

          </label>

          <button
            className="tool-icon-button"
            onClick={() => changePage(pageNumber + 1)}
            disabled={
              !numPages || pageNumber >= numPages
            }
            aria-label="Next page"
            title="Next page"
          >
            ›
          </button>

        </div>

        <div className="toolbar-divider" />

        <div className="toolbar-group zoom-controls">

          <button
            className="tool-icon-button"
            onClick={() =>
              setScale(value =>
                Math.max(
                  0.7,
                  Number((value - 0.1).toFixed(1))
                )
              )
            }
            disabled={scale <= 0.7}
            aria-label="Zoom out"
            title="Zoom out"
          >
            −
          </button>

          <span className="zoom-value">
            {Math.round(scale * 100)}%
          </span>

          <button
            className="tool-icon-button"
            onClick={() =>
              setScale(value =>
                Math.min(
                  1.5,
                  Number((value + 0.1).toFixed(1))
                )
              )
            }
            disabled={scale >= 1.5}
            aria-label="Zoom in"
            title="Zoom in"
          >
            +
          </button>

          <button
            className="fit-button"
            onClick={() => setScale(1)}
            title="Fit entire page"
          >
            Fit page
          </button>

        </div>

        <div className="toolbar-spacer" />

        <div className="reader-tool-hint">

          <span className="hint-sparkle">
            ✳
          </span>

          Select text to annotate or ask AI

        </div>

      </div>

      <div
        className="pdf-page-area"
        ref={containerRef}
        onMouseUp={handleTextSelection}
        onTouchEnd={handleTextSelection}
      >

        {error ? (

          <div className="pdf-message pdf-error">
            {error}
          </div>

        ) : (

          <Document
            key={fileUrl}
            file={fileUrl}
            onLoadSuccess={handleLoadSuccess}
            onLoadError={handleLoadError}
            loading={
              <div className="pdf-message">
                <span className="loading-dot" />
                Preparing your book…
              </div>
            }
            error={
              <div className="pdf-message pdf-error">
                Unable to open this PDF.
              </div>
            }
          >

            {numPages > 0 && renderedPageWidth > 0 && (

              <Page
                key={`${pageNumber}-${scale}`}
                pageNumber={pageNumber}
                width={renderedPageWidth}
                renderTextLayer
                renderAnnotationLayer
              />

            )}

          </Document>

        )}

        {selection && !annotationType && (

          <div
            className="selection-toolbar"
            style={{
              top: selection.top,
              left: selection.left
            }}
            onMouseDown={event =>
              event.preventDefault()
            }
            onTouchStart={event =>
              event.stopPropagation()
            }
          >

            <span className="selection-toolbar-label">
              YOUR READING TOOLS
            </span>

            <div className="selection-toolbar-actions">

              <button
                onClick={() =>
                  openAnnotationEditor('highlight')
                }
              >
                🖍 Highlight
              </button>

              <button
                onClick={() =>
                  openAnnotationEditor('note')
                }
              >
                📝 Note
              </button>

              <button
                onClick={() =>
                  openAnnotationEditor('bookmark')
                }
              >
                🔖 Bookmark
              </button>

            </div>

            <div className="selection-toolbar-actions">

              <button
                onClick={() =>
                  handlePassageAction('explain')
                }
              >
                ✧ Explain
              </button>

              <button
                onClick={() =>
                  handlePassageAction('simplify')
                }
              >
                ≋ Simplify
              </button>

              <button
                onClick={() =>
                  handlePassageAction('summarize')
                }
              >
                ☷ Summarize
              </button>

              <button
                onClick={() =>
                  handlePassageAction('examples')
                }
              >
                ✎ Examples
              </button>

            </div>

          </div>

        )}

      </div>

      {selection && annotationType && (

        <div
          className="annotation-modal-backdrop"
          onMouseDown={event => {

            if (
              event.target === event.currentTarget &&
              !isSaving
            ) {
              closeSelection()
            }

          }}
        >

          <div
            className="annotation-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="annotation-modal-title"
          >

            <div className="annotation-modal-header">

              <div>

                <span className="reader-eyebrow">
                  PERSONAL KNOWLEDGE
                </span>

                <h2 id="annotation-modal-title">

                  {annotationType === 'highlight'
                    ? 'Save highlight'
                    : annotationType === 'note'
                      ? 'Add a note'
                      : 'Save bookmark'}

                </h2>

              </div>

              <button
                className="annotation-close-button"
                onClick={closeSelection}
                disabled={isSaving}
                aria-label="Close"
              >
                ×
              </button>

            </div>

            <div className="annotation-selected-text">

              <span>
                Selected text · Page {selection.page}
              </span>

              <p>
                {selection.text}
              </p>

            </div>

            {annotationType === 'highlight' && (

              <div className="annotation-field">

                <label>
                  Choose highlight color
                </label>

                <div className="highlight-color-options">

                  {HIGHLIGHT_COLORS.map(color => (

                    <button
                      key={color.value}
                      type="button"
                      className={`highlight-color-option ${
                        highlightColor === color.value
                          ? 'selected'
                          : ''
                      }`}
                      style={{
                        backgroundColor: color.value
                      }}
                      title={color.name}
                      aria-label={`${color.name} highlight`}
                      aria-pressed={
                        highlightColor === color.value
                      }
                      onClick={() =>
                        setHighlightColor(color.value)
                      }
                    />

                  ))}

                </div>

              </div>

            )}

            {annotationType === 'note' && (

              <div className="annotation-field">

                <label htmlFor="annotation-note">
                  Your note
                </label>

                <textarea
                  id="annotation-note"
                  value={noteText}
                  onChange={event =>
                    setNoteText(event.target.value)
                  }
                  placeholder="Write what you understood, an important idea, or a question..."
                  rows={4}
                  maxLength={4000}
                />

              </div>

            )}

            <div className="annotation-field">

              <label htmlFor="annotation-visibility">
                Visibility
              </label>

              <select
                id="annotation-visibility"
                value={visibility}
                onChange={event =>
                  setVisibility(
                    event.target.value as AnnotationVisibility
                  )
                }
              >

                <option value="private">
                  Private — only me
                </option>

                <option value="public">
                  Public — share with others
                </option>

              </select>

            </div>

            {saveError && (

              <p
                className="annotation-save-error"
                role="alert"
              >
                {saveError}
              </p>

            )}

            <div className="annotation-modal-actions">

              <button
                className="annotation-cancel-button"
                onClick={closeSelection}
                disabled={isSaving}
              >
                Cancel
              </button>

              <button
                className="annotation-save-button"
                onClick={saveAnnotation}
                disabled={
                  isSaving ||
                  (
                    annotationType === 'note' &&
                    !noteText.trim()
                  )
                }
              >
                {isSaving
                  ? 'Saving...'
                  : 'Save to My Knowledge'}
              </button>

            </div>

          </div>

        </div>

      )}

      <footer className="reader-footer">

        <span>
          <span className="footer-live-dot" />
          Page {pageNumber} of {numPages || '—'}
        </span>

        <span>
          Powered by <strong>ReadMind AI</strong>
        </span>

      </footer>

    </section>
  )
}

export default PDFReader
