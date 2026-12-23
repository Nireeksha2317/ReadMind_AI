
import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { ReadingAction } from '../reader/PDFReader'
import './AIAssistant.css'

interface SelectedRequest {
  id: number
  passage: {
    text: string
    page: number
  }
  action: ReadingAction
}

interface Source {
  book: string
  page_number: number
  chunk_id?: string
  evidence?: string
}

interface Message {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
}

interface ChatConversation {
  id: string
  bookId: string
  bookTitle: string
  title: string
  messages: Message[]
  createdAt: number
  updatedAt: number
}

interface AIAssistantProps {
  bookId: string
  bookTitle: string
  onSourceClick?: (page: number) => void
  selectedRequest?: SelectedRequest | null
}

const API_URL = 'http://127.0.0.1:8000'
const STORAGE_KEY = 'readmind_chat_history'

const ACTION_LABELS: Record<ReadingAction, string> = {
  explain: 'Explain this selected passage clearly.',
  simplify: 'Simplify this selected passage.',
  summarize: 'Summarize this selected passage.',
  examples: 'Give practical examples for this selected passage.'
}

function loadConversations(): ChatConversation[] {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)

    if (!saved) return []

    const parsed = JSON.parse(saved)

    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function createChatId() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

function AIAssistant({
  bookId,
  bookTitle,
  onSourceClick,
  selectedRequest
}: AIAssistantProps) {

  const [conversations, setConversations] = useState<ChatConversation[]>(
    loadConversations
  )

  const [activeChatId, setActiveChatId] = useState<string | null>(() => {
    const existing = loadConversations()
      .filter(chat => chat.bookId === bookId)
      .sort((a, b) => b.updatedAt - a.updatedAt)

    return existing[0]?.id ?? null
  })

  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [isHistoryOpen, setIsHistoryOpen] = useState(false)

  const messagesContainerRef = useRef<HTMLDivElement>(null)
  const lastRequestIdRef = useRef<number | null>(null)

  const messages =
    conversations.find(chat => chat.id === activeChatId)?.messages ?? []

  const bookConversations = conversations
    .filter(chat => chat.bookId === bookId)
    .sort((a, b) => b.updatedAt - a.updatedAt)

  // Save conversations in browser storage.
  useEffect(() => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(conversations)
      )
    } catch (storageError) {
      console.error('Unable to save chat history:', storageError)
      setError('Unable to save chat history in this browser.')
    }
  }, [conversations])

  // Create a new conversation.
  const createConversation = () => {
    const now = Date.now()

    const newConversation: ChatConversation = {
      id: createChatId(),
      bookId,
      bookTitle,
      title: 'New chat',
      messages: [],
      createdAt: now,
      updatedAt: now
    }

    setConversations(previous => [
      newConversation,
      ...previous
    ])

    setActiveChatId(newConversation.id)
    setQuestion('')
    setError('')
    lastRequestIdRef.current = null

    return newConversation.id
  }

  // Select the latest conversation when the current book changes.
  useEffect(() => {
    const existingChats = conversations
      .filter(chat => chat.bookId === bookId)
      .sort((a, b) => b.updatedAt - a.updatedAt)

    if (existingChats.length > 0) {
      setActiveChatId(existingChats[0].id)
    } else {
      createConversation()
    }

    setQuestion('')
    setError('')
    setIsHistoryOpen(false)
    lastRequestIdRef.current = null
  }, [bookId])

  // Scroll only the conversation.
  useEffect(() => {
    const container = messagesContainerRef.current

    if (container) {
      container.scrollTo({
        top: container.scrollHeight,
        behavior: 'smooth'
      })
    }
  }, [messages, loading])

  // Open an existing conversation.
  const openConversation = (chatId: string) => {
    if (loading || chatId === activeChatId) {
      setIsHistoryOpen(false)
      return
    }

    setActiveChatId(chatId)
    setQuestion('')
    setError('')
    setIsHistoryOpen(false)
    lastRequestIdRef.current = null
  }

  // Delete one conversation.
  const deleteConversation = (chatId: string) => {
    if (loading) return

    const chatToDelete = conversations.find(
      chat => chat.id === chatId
    )

    if (!chatToDelete) return

    const confirmed = window.confirm(
      `Delete "${chatToDelete.title}"? This conversation cannot be recovered.`
    )

    if (!confirmed) return

    const remainingChats = conversations
      .filter(chat => chat.id !== chatId)
      .filter(chat => chat.bookId === bookId)
      .sort((a, b) => b.updatedAt - a.updatedAt)

    setConversations(previous =>
      previous.filter(chat => chat.id !== chatId)
    )

    if (activeChatId === chatId) {
      setActiveChatId(remainingChats[0]?.id ?? null)
      setQuestion('')
      setError('')
      lastRequestIdRef.current = null
    }
  }

  // Clear all conversations for the current book.
  const clearAllHistory = () => {
    if (loading || bookConversations.length === 0) return

    const confirmed = window.confirm(
      `Delete all ${bookConversations.length} conversation(s) for "${bookTitle}"? This action cannot be undone.`
    )

    if (!confirmed) return

    setConversations(previous =>
      previous.filter(chat => chat.bookId !== bookId)
    )

    setActiveChatId(null)
    setQuestion('')
    setError('')
    setIsHistoryOpen(false)
    lastRequestIdRef.current = null
  }

  // Update messages in a conversation.
  const updateConversationMessages = (
    chatId: string,
    newMessage: Message
  ) => {
    setConversations(previous =>
      previous.map(chat => {
        if (chat.id !== chatId) return chat

        const updatedMessages = [
          ...chat.messages,
          newMessage
        ]

        const firstUserMessage = updatedMessages.find(
          message => message.role === 'user'
        )

        return {
          ...chat,
          title:
            chat.title === 'New chat' && firstUserMessage
              ? firstUserMessage.content
                  .split('\n')[0]
                  .slice(0, 40)
              : chat.title,
          messages: updatedMessages,
          updatedAt: Date.now()
        }
      })
    )
  }

  const sendMessage = async (
    overrideQuestion?: string,
    selectedContext?: SelectedRequest
  ) => {
    const trimmedQuestion = (
      overrideQuestion ?? question
    ).trim()

    if (trimmedQuestion.length < 3 || loading) return

    // Ensure the message belongs to the current conversation.
    let chatId = activeChatId

    const activeChat = conversations.find(
      chat => chat.id === chatId && chat.bookId === bookId
    )

    if (!activeChat) {
      chatId = createConversation()
    }

    if (!chatId) return

    const userMessage: Message = {
      id: Date.now(),
      role: 'user',
      content: selectedContext
        ? `${trimmedQuestion}\n\nSelected from PDF page ${selectedContext.passage.page}`
        : trimmedQuestion
    }

    updateConversationMessages(chatId, userMessage)

    setQuestion('')
    setLoading(true)
    setError('')

    try {
      const requestBody = {
        question: trimmedQuestion,
        book_id: bookId,
        top_k: 5,
        selected_text: selectedContext?.passage.text ?? null,
        selected_page: selectedContext?.passage.page ?? null,
        action: selectedContext?.action ?? 'ask'
      }

      console.log('SELECTED PASSAGE REQUEST:', requestBody)

      const response = await fetch(`${API_URL}/chat/ask`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(requestBody)
      })

      console.log('AI API response status:', response.status)

      const data = await response.json()

      console.log('AI API response data:', data)

      if (!response.ok) {
        throw new Error(
          data.detail || 'Unable to generate an answer.'
        )
      }

      if (!data.answer || typeof data.answer !== 'string') {
        throw new Error(
          'The API response did not contain a valid answer.'
        )
      }

      const assistantMessage: Message = {
        id: Date.now() + 1,
        role: 'assistant',
        content: data.answer,
        sources: data.sources || []
      }

      updateConversationMessages(chatId, assistantMessage)

    } catch (err) {
      console.error('AI Assistant error:', err)

      setError(
        err instanceof Error
          ? err.message
          : 'Something went wrong. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  // Handle selected-passage actions from the PDF reader.
  useEffect(() => {
    if (!selectedRequest) return

    if (lastRequestIdRef.current === selectedRequest.id) {
      return
    }

    lastRequestIdRef.current = selectedRequest.id

    const prompt = ACTION_LABELS[selectedRequest.action]

    void sendMessage(prompt, selectedRequest)
  }, [selectedRequest?.id])

  const handleKeyDown = (
    event: KeyboardEvent<HTMLTextAreaElement>
  ) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void sendMessage()
    }
  }

  // Start a new conversation without deleting previous chats.
  const startNewConversation = () => {
    if (loading) return

    createConversation()
    setIsHistoryOpen(false)
  }

  // Toggle Chat History.
  const toggleChatHistory = () => {
    setIsHistoryOpen(previous => !previous)
  }

  return (
    <section className="ai-assistant">

      {/* Header */}
      <header className="ai-header">
        <div className="ai-heading">
          <div className="ai-avatar">✳</div>

          <div className="ai-heading-info">
            <h2>ReadMind AI</h2>
            <p>Reading assistant · {bookTitle}</p>
          </div>
        </div>

        <div className="ai-header-actions">

          <button
            className={`history-toggle-btn ${
              isHistoryOpen ? 'active' : ''
            }`}
            onClick={toggleChatHistory}
            title="Chat History"
            aria-expanded={isHistoryOpen}
          >
            <span>◷</span>
            Chat History
          </button>

          <button
            className="new-chat-button"
            onClick={startNewConversation}
            disabled={loading}
          >
            + New chat
          </button>

        </div>
      </header>

      <div className="ai-context">
        <span className="context-dot" />
        <span>Answers grounded in your current book</span>
      </div>

      {/* Chat history and conversation layout */}
      <div className="ai-chat-layout">

        {/* Chat History Sidebar */}
        {isHistoryOpen && (
          <aside className="chat-history">

            <button
              className="history-new-chat"
              onClick={startNewConversation}
              disabled={loading}
            >
              + New Chat
            </button>

            <div className="history-heading-row">
              <h3 className="history-heading">
                Recent Conversations
              </h3>

              <button
                className="history-clear-button"
                onClick={clearAllHistory}
                disabled={loading || bookConversations.length === 0}
                title="Delete all conversations for this book"
              >
                Clear all
              </button>
            </div>

            {bookConversations.length === 0 ? (
              <p className="history-empty">
                No conversation history. Start a new chat!
              </p>
            ) : (
              bookConversations.map(chat => (
                <div
                  key={chat.id}
                  className={`history-item-row ${
                    activeChatId === chat.id ? 'active' : ''
                  }`}
                >
                  <button
                    className={`history-item ${
                      activeChatId === chat.id ? 'active' : ''
                    }`}
                    onClick={() => openConversation(chat.id)}
                    disabled={loading}
                  >
                    <span className="history-item-title">
                      {chat.title}
                    </span>

                    <span className="history-item-preview">
                      {chat.messages.length > 0
                        ? chat.messages[chat.messages.length - 1].content
                        : 'No messages yet'}
                    </span>
                  </button>

                  <button
                    className="history-delete-button"
                    onClick={() => deleteConversation(chat.id)}
                    disabled={loading}
                    title="Delete conversation"
                    aria-label={`Delete ${chat.title}`}
                  >
                    <span>🗑</span>
                  </button>
                </div>
              ))
            )}

          </aside>
        )}

        {/* Active Conversation */}
        <div className="chat-main">

          <div className="chat-messages" ref={messagesContainerRef}>

            {messages.length === 0 && (
              <div className="chat-welcome">
                <div className="welcome-sparkle">✳</div>

                <h3>Let's explore this book.</h3>

                <p>
                  Ask questions, understand difficult concepts,
                  and discover useful insights from your reading.
                </p>

                <div className="suggested-questions">
                  <button
                    onClick={() =>
                      setQuestion('Summarize the main ideas of this book.')
                    }
                  >
                    Summarize this book →
                  </button>

                  <button
                    onClick={() =>
                      setQuestion('Explain the important concepts in this book.')
                    }
                  >
                    Explain key concepts →
                  </button>

                  <button
                    onClick={() =>
                      setQuestion('What are the important topics I should understand?')
                    }
                  >
                    Important topics →
                  </button>
                </div>
              </div>
            )}

            {messages.map(message => (
              <article
                key={message.id}
                className={`chat-message ${message.role}`}
              >
                <div className="message-avatar">
                  {message.role === 'assistant' ? '✳' : 'N'}
                </div>

                <div className="message-content">
                  <span className="message-author">
                    {message.role === 'assistant'
                      ? 'ReadMind AI'
                      : 'You'}
                  </span>

                  <p className="message-text">
                    {message.content}
                  </p>

                  {message.sources &&
                    message.sources.length > 0 && (
                      <div className="source-section">
                        <span className="source-heading">
                          Sources from your book
                        </span>

                        <div className="source-list">
                          {message.sources.map((source, index) => (
                            <button
                              key={`${source.chunk_id ?? source.page_number}-${index}`}
                              className="source-chip"
                              onClick={() =>
                                onSourceClick?.(source.page_number)
                              }
                              title={`Open page ${source.page_number}`}
                            >
                              <span>↗</span>
                              Page {source.page_number}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                </div>
              </article>
            ))}

            {loading && (
              <div className="typing-indicator">
                <span className="message-avatar">✳</span>

                <div>
                  <span className="message-author">
                    ReadMind AI
                  </span>
                  <p>Thinking about your question...</p>
                </div>
              </div>
            )}

          </div>

          {error && (
            <div className="chat-error">
              {error}
            </div>
          )}

          {/* Message Composer */}
          <div className="chat-composer">
            <textarea
              value={question}
              onChange={event => setQuestion(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask anything about this book..."
              rows={2}
              maxLength={2000}
              disabled={loading}
            />

            <div className="composer-footer">
              <span>
                Enter to send · Shift + Enter for a new line
              </span>

              <button
                className="send-button"
                onClick={() => void sendMessage()}
                disabled={loading || question.trim().length < 3}
              >
                {loading ? 'Thinking...' : 'Send ↑'}
              </button>
            </div>
          </div>

        </div>
      </div>
    </section>
  )
}

export default AIAssistant
