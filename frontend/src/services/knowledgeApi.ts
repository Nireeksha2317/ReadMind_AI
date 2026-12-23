
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export const USER_ID = import.meta.env.VITE_DEMO_USER_ID

export interface KnowledgeRequest {
  user_id: string
  book_id?: string
}

export interface AnnotationTopic {
  category: string
  confidence: number
  method: string
  created_at: string
}

export interface Annotation {
  id: string
  user_id: string
  book_id: string
  annotation_type: 'highlight' | 'note' | 'bookmark'
  content: string
  page_number: number | null
  visibility: 'private' | 'public'
  highlight_color?: string | null
  created_at: string
  updated_at: string | null
  last_viewed_at: string | null
  revisit_count: number
  topics: AnnotationTopic[]
}

export interface AnnotationsResponse {
  agent: string
  action: string
  total_annotations: number
  result: Annotation[]
  status: string
}

// Payload sent when saving an annotation from the PDF Reader.
export interface CreateAnnotationRequest {
  book_id: string
  annotation_type: 'highlight' | 'note' | 'bookmark'
  content: string
  page_number: number
  visibility: 'private' | 'public'
  highlight_color?: string | null
}

export interface CreateAnnotationResponse {
  agent: string
  action: string
  result: Annotation
  status: string
}

export interface AskKnowledgeRequest extends KnowledgeRequest {
  question: string
}

async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers
    }
  })

  if (!response.ok) {
    const errorText = await response.text()
    throw new Error(`API Error (${response.status}): ${errorText}`)
  }

  return response.json() as Promise<T>
}

function getUserId(): string {
  if (!USER_ID?.trim()) {
    throw new Error('VITE_DEMO_USER_ID is not configured.')
  }

  return USER_ID.trim()
}

function buildQuery(params: KnowledgeRequest): string {
  const query = new URLSearchParams({
    user_id: params.user_id
  })

  if (params.book_id) {
    query.set('book_id', params.book_id)
  }

  return query.toString()
}

export const knowledgeApi = {
  // Create a new highlight, note, or bookmark.
  createAnnotation: (annotation: CreateAnnotationRequest) =>
    apiRequest<CreateAnnotationResponse>(
      '/knowledge/annotations',
      {
        method: 'POST',
        body: JSON.stringify({
          ...annotation,
          user_id: getUserId()
        })
      }
    ),
  
  // Record when a user opens a saved annotation in the reader.
  recordRevisit: (annotation_id: string) =>
    apiRequest<{
      action: string
      status: string
      annotation_id: string
    }>('/knowledge/annotations/revisit', {
      method: 'POST',
      body: JSON.stringify({
        user_id: getUserId(),
        annotation_id
      })
    }),

  // Retrieve saved annotations.
  getAnnotations: (book_id?: string) =>
    apiRequest<AnnotationsResponse>(
      `/knowledge/annotations?${buildQuery({
        user_id: getUserId(),
        book_id
      })}`
    ),

  // Automatically categorize saved annotations.
  categorize: (book_id?: string) =>
    apiRequest('/knowledge/categorize', {
      method: 'POST',
      body: JSON.stringify({
        user_id: getUserId(),
        book_id
      })
    }),

  getGraph: (book_id?: string) =>
    apiRequest(`/knowledge/graph?${buildQuery({
      user_id: getUserId(),
      book_id
    })}`),

  getSummary: (book_id?: string) =>
    apiRequest(`/knowledge/summary?${buildQuery({
      user_id: getUserId(),
      book_id
    })}`),

  getMemory: (book_id?: string) =>
    apiRequest(`/knowledge/memory?${buildQuery({
      user_id: getUserId(),
      book_id
    })}`),

  ask: (question: string, book_id?: string) =>
    apiRequest('/knowledge/ask', {
      method: 'POST',
      body: JSON.stringify({
        user_id: getUserId(),
        question,
        book_id
      })
    }),

  getOverview: (book_id?: string) =>
    apiRequest(`/knowledge/overview?${buildQuery({
      user_id: getUserId(),
      book_id
    })}`)
}

// ─────────────────────────────────────────────
// CROSS-BOOK INTELLIGENCE API
// ─────────────────────────────────────────────

export interface CrossBookAnnotation {
  annotation_id: string
  book_id: string
  annotation_type: 'highlight' | 'note' | 'bookmark'
  content: string
  page_number: number | null
  visibility: 'private' | 'public'
  created_at: string
  topics: {
    category: string
    confidence: number
  }[]
  concepts: unknown[]
  relevance_score: number
  match_type: 'direct' | 'related'
  matched_by: string[]
}

export interface CrossBookSearchResponse {
  success: boolean
  data: {
    query: string
    total_matches: number
    total_books: number
    books: {
      book_id: string
      annotation_count: number
      annotations: CrossBookAnnotation[]
    }[]
  }
}

export interface CrossBookCitation {
  annotation_id: string
  book_id: string
  page_number: number
  evidence: string
}

export interface CrossBookAnalysis {
  topic: string
  consolidated_summary: string
  common_themes: {
    theme: string
    explanation: string
    source_annotation_ids: string[]
  }[]
  differences: {
    aspect: string
    explanations: {
      book_id: string
      explanation: string
    }[]
    source_annotation_ids: string[]
  }[]
  key_insights: {
    insight: string
    source_annotation_ids: string[]
  }[]
  citations: CrossBookCitation[]
  book_count: number
  comparison_possible: boolean
}

export interface CrossBookCompareResponse {
  success: boolean
  data: {
    retrieval: {
      total_matches: number
      total_books: number
    }
    analysis: CrossBookAnalysis
  }
}

export const crossBookApi = {
  search: (query: string, top_k = 20, include_bookmarks = false) =>
    apiRequest<CrossBookSearchResponse>('/cross-book/search', {
      method: 'POST',
      body: JSON.stringify({
        user_id: getUserId(),
        query,
        top_k,
        include_bookmarks
      })
    }),

  compare: (query: string, top_k = 20, include_bookmarks = false) =>
    apiRequest<CrossBookCompareResponse>('/cross-book/compare', {
      method: 'POST',
      body: JSON.stringify({
        user_id: getUserId(),
        query,
        top_k,
        include_bookmarks
      })
    })
}
