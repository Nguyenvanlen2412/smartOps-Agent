import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { Headphones, MessageCircle, Send, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError, request, type ChatResponse, type Session } from './api'
import { ChatOrderPreview } from './chat-order-preview'
import './chat.css'

const messageLimit = 4000
const suggestions = ['Đơn hàng của tôi đang ở đâu?', 'Chính sách đổi trả thế nào?', 'Tìm laptop dưới 20 triệu']

type ChatProps = {
  open: boolean
  onOpen: (open: boolean) => void
  session: Session | null
  onExpire: (token: string) => void
  onOrderChanged: () => void
}

export function ChatWidget({ open, onOpen, session, onExpire, onOrderChanged }: ChatProps) {
  const launcher = useRef<HTMLButtonElement>(null)
  const close = useRef<HTMLButtonElement>(null)
  const signedIn = Boolean(session)

  useEffect(() => {
    if (open) close.current?.focus()
  }, [open, signedIn])

  function closePanel() {
    onOpen(false)
    requestAnimationFrame(() => launcher.current?.focus())
  }

  return <div className="chat-widget">
    <button ref={launcher} type="button" className="chat-launcher" hidden={open} onClick={() => onOpen(true)} aria-controls="techshop-chat" aria-expanded={open}>
      <MessageCircle size={22} aria-hidden="true" /> Trợ lý TechShop
    </button>
    <section id="techshop-chat" className="chat-panel" role="dialog" aria-labelledby="chat-title" hidden={!open} onKeyDown={(event) => {
      if (event.key === 'Escape') { event.stopPropagation(); closePanel() }
    }}>
      <header className="chat-header">
        <span className="chat-brand"><Headphones size={21} aria-hidden="true" /></span>
        <h2 id="chat-title">Trợ lý TechShop</h2>
        <button ref={close} className="chat-close" type="button" aria-label="Đóng trợ lý" onClick={closePanel}><X aria-hidden="true" size={21} /></button>
      </header>
      {session ? <Conversation key={session.access_token} token={session.access_token} open={open} onExpire={onExpire} onOrderChanged={onOrderChanged} onClose={closePanel} />
        : <div className="chat-guest">
          <p>Đăng nhập để hỏi về sản phẩm, chính sách cửa hàng và đơn hàng của bạn.</p>
          <Link className="button primary" to="/tai-khoan?next=chat" onClick={() => onOpen(false)}>Đăng nhập</Link>
        </div>}
    </section>
  </div>
}

type Turn = ChatResponse & { message: string }
type ConversationProps = Pick<ChatProps, 'open' | 'onExpire' | 'onOrderChanged'> & { token: string; onClose: () => void }

function Conversation({ token, open, onExpire, onOrderChanged, onClose }: ConversationProps) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const [sending, setSending] = useState('')
  const [error, setError] = useState('')
  const inFlight = useRef<AbortController | null>(null)
  const log = useRef<HTMLDivElement>(null)

  useEffect(() => () => inFlight.current?.abort(), [])

  useEffect(() => {
    if (open && log.current) log.current.scrollTop = log.current.scrollHeight
  }, [open, turns, sending])

  async function send(value: string) {
    const message = value.trim()
    if (!message || message.length > messageLimit || inFlight.current) return

    const controller = new AbortController()
    inFlight.current = controller
    const { signal } = controller
    setDraft('')
    setSending(message)
    setError('')
    try {
      const { data } = await request<ChatResponse>('/chat', { token, signal, body: { message } })
      if (signal.aborted) return
      setTurns((current) => [...current, { message, ...data }])
    } catch (error) {
      if (signal.aborted) return
      if (error instanceof ApiError && error.status === 401) {
        onExpire(token)
        return
      }
      setDraft(message)
      setError('Trợ lý chưa phản hồi. Vui lòng thử lại.')
    } finally {
      inFlight.current = null
      if (!signal.aborted) setSending('')
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void send(draft)
  }

  function enterToSend(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  return <>
    <div className="chat-log" ref={log} role="log" aria-label="Cuộc trò chuyện" tabIndex={0}>
      <div className="chat-bubble assistant"><span className="chat-sr-only">Trợ lý: </span>Bạn cần TechShop hỗ trợ gì?</div>
      {turns.map((turn, index) => <div className="chat-turn" key={index}>
        <div className="chat-bubble customer"><span className="chat-sr-only">Bạn: </span>{turn.message}</div>
        {turn.reply.trim() && <div className="chat-bubble assistant"><span className="chat-sr-only">Trợ lý: </span>{turn.reply}</div>}
        {turn.order_previews.map((preview) => <ChatOrderPreview key={preview.action_id} preview={preview} token={token} onExpire={onExpire} onOrderChanged={onOrderChanged} onClose={onClose} />)}
        {!turn.reply.trim() && !turn.order_previews.length && <div className="chat-bubble assistant">Trợ lý chưa có câu trả lời cho yêu cầu này.</div>}
      </div>)}
      {sending && <div className="chat-turn">
        <div className="chat-bubble customer"><span className="chat-sr-only">Bạn: </span>{sending}</div>
        <p className="chat-pending" role="status">Trợ lý đang trả lời…</p>
      </div>}
      {!turns.length && !sending && !error && <div className="chat-suggestions">
        {suggestions.map((suggestion) => <button type="button" key={suggestion} onClick={() => void send(suggestion)}>{suggestion}</button>)}
      </div>}
    </div>
    <form className="chat-compose" onSubmit={submit}>
      {error && <p className="chat-error" role="alert">{error}</p>}
      <div className="chat-input-row">
        <textarea aria-label="Tin nhắn" placeholder="Nhập tin nhắn…" rows={2} maxLength={messageLimit} value={draft} readOnly={Boolean(sending)} onChange={(event) => setDraft(event.target.value)} onKeyDown={enterToSend} />
        <button type="submit" className="chat-send" aria-label="Gửi tin nhắn" disabled={Boolean(sending) || !draft.trim()}><Send aria-hidden="true" size={19} /></button>
      </div>
    </form>
  </>
}
