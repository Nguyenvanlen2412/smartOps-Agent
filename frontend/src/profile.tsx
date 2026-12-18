import { useEffect, useState, type FormEvent } from 'react'
import { CheckCircle2, CreditCard, KeyRound, LifeBuoy, Package, Send, UserRound } from 'lucide-react'
import { Link, Navigate } from 'react-router-dom'
import {
  ApiError,
  request,
  type Order,
  type Session,
  type SupportTicket,
  type Transaction,
  type UserProfile,
  type UserSummary,
  useResource,
} from './api'
import { formatDate, formatPaymentMethod, formatPrice, formatTicketStatus } from './catalog'
import { PageState } from './storefront'

export function ProfilePage({ session, onExpire }: { session: Session | null; onExpire: (token: string) => void }) {
  const token = session?.access_token
  const summary = useResource<UserSummary>(token ? '/users/me/summary' : '', token)
  const transactions = useResource<Transaction[]>(token ? '/transactions/me' : '', token)

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [initialized, setInitialized] = useState(false)
  const [profileBusy, setProfileBusy] = useState(false)
  const [profileMessage, setProfileMessage] = useState('')
  const [profileError, setProfileError] = useState('')

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordBusy, setPasswordBusy] = useState(false)
  const [passwordMessage, setPasswordMessage] = useState('')
  const [passwordError, setPasswordError] = useState('')

  const expired = (summary.error instanceof ApiError && summary.error.status === 401)
    || (transactions.error instanceof ApiError && transactions.error.status === 401)

  useEffect(() => {
    if (token && expired) onExpire(token)
  }, [expired, token, onExpire])

  const profileData = summary.result?.data
  useEffect(() => {
    if (profileData && !initialized) {
      setName(profileData.name)
      setEmail(profileData.email)
      setInitialized(true)
    }
  }, [profileData, initialized])

  if (!token) return <Navigate to="/tai-khoan?next=profile" replace />

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token || profileBusy) return
    setProfileError('')
    setProfileMessage('')
    setProfileBusy(true)
    try {
      const { data } = await request<UserProfile>('/users/me', {
        method: 'PATCH',
        token,
        body: { name: name.trim(), email: email.trim() },
      })
      setName(data.name)
      setEmail(data.email)
      setProfileMessage('Đã cập nhật thông tin tài khoản.')
      summary.retry()
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onExpire(token)
        return
      }
      if (err instanceof ApiError && err.status === 409) {
        setProfileError('Email này đã được sử dụng bởi tài khoản khác.')
      } else if (err instanceof ApiError && err.status === 422) {
        setProfileError('Vui lòng kiểm tra lại họ tên và định dạng email.')
      } else {
        setProfileError('Không thể cập nhật thông tin. Vui lòng thử lại.')
      }
    } finally {
      setProfileBusy(false)
    }
  }

  async function savePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token || passwordBusy) return
    setPasswordError('')
    setPasswordMessage('')
    if (newPassword.length < 12) {
      setPasswordError('Mật khẩu mới cần có ít nhất 12 ký tự.')
      return
    }
    if (newPassword !== confirmPassword) {
      setPasswordError('Mật khẩu xác nhận không khớp.')
      return
    }
    setPasswordBusy(true)
    try {
      await request('/auth/change-password', {
        method: 'POST',
        token,
        body: { current_password: currentPassword, new_password: newPassword },
      })
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setPasswordMessage('Đã đổi mật khẩu thành công. Các phiên đăng nhập ở thiết bị khác đã được đăng xuất.')
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setPasswordError('Mật khẩu hiện tại không đúng.')
      } else if (err instanceof ApiError && err.status === 422) {
        setPasswordError('Mật khẩu mới cần có từ 12 đến 1024 ký tự.')
      } else {
        setPasswordError('Không thể đổi mật khẩu. Vui lòng thử lại.')
      }
    } finally {
      setPasswordBusy(false)
    }
  }

  return (
    <main id="noi-dung" className="store-container inner-page profile-page">
      <h1>Hồ sơ của tôi</h1>
      {summary.error ? <PageState title="Không tải được hồ sơ" message={summary.error.message} retry={summary.retry} />
        : summary.pending ? <PageState title="Đang tải hồ sơ" />
        : profileData && <>
          <section className="profile-stats" aria-label="Tổng quan tài khoản">
            <article className="stat-card">
              <span className="stat-label"><UserRound size={16} aria-hidden="true" /> Mã khách hàng</span>
              <strong>{profileData.user_id}</strong>
              <small>{session.role === 'admin' ? 'Quản trị viên' : 'Khách hàng TechShop'}</small>
            </article>
            <Link to="/don-hang" className="stat-card stat-link">
              <span className="stat-label"><Package size={16} aria-hidden="true" /> Đơn hàng</span>
              <strong>{profileData.total_orders}</strong>
              <small>{profileData.active_orders_count} đơn đang hoạt động</small>
            </Link>
            <Link to="/ho-tro" className="stat-card stat-link">
              <span className="stat-label"><LifeBuoy size={16} aria-hidden="true" /> Yêu cầu hỗ trợ</span>
              <strong>{profileData.total_tickets}</strong>
              <small>{profileData.open_tickets_count} yêu cầu đang mở</small>
            </Link>
          </section>

          <div className="profile-grid">
            <section className="profile-card">
              <h2><UserRound size={18} aria-hidden="true" /> Thông tin cá nhân</h2>
              <form className="account-form" onSubmit={saveProfile}>
                <label>
                  Họ và tên
                  <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
                </label>
                <label>
                  Email đăng nhập
                  <input type="email" required maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} />
                </label>
                {profileMessage && <p className="success-note" role="status"><CheckCircle2 size={17} aria-hidden="true" /> {profileMessage}</p>}
                {profileError && <p className="error-note" role="alert">{profileError}</p>}
                <button className="button primary" disabled={profileBusy}>{profileBusy ? 'Đang lưu…' : 'Lưu thay đổi'}</button>
              </form>
            </section>

            <section className="profile-card">
              <h2><KeyRound size={18} aria-hidden="true" /> Đổi mật khẩu</h2>
              <form className="account-form" onSubmit={savePassword}>
                <label>
                  Mật khẩu hiện tại
                  <input type="password" autoComplete="current-password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
                </label>
                <label>
                  Mật khẩu mới
                  <input type="password" autoComplete="new-password" required minLength={12} maxLength={1024} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
                </label>
                <label>
                  Xác nhận mật khẩu mới
                  <input type="password" autoComplete="new-password" required minLength={12} maxLength={1024} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
                </label>
                <p className="field-note">Mật khẩu tối thiểu 12 ký tự.</p>
                {passwordMessage && <p className="success-note" role="status"><CheckCircle2 size={17} aria-hidden="true" /> {passwordMessage}</p>}
                {passwordError && <p className="error-note" role="alert">{passwordError}</p>}
                <button className="button primary" disabled={passwordBusy}>{passwordBusy ? 'Đang cập nhật…' : 'Đổi mật khẩu'}</button>
              </form>
            </section>
          </div>

          <section className="profile-card transactions-section">
            <h2><CreditCard size={18} aria-hidden="true" /> Lịch sử giao dịch gần đây</h2>
            {transactions.pending ? <p className="field-note">Đang tải giao dịch…</p>
              : transactions.result?.data.length ? (
                <ul className="transactions-list">
                  {transactions.result.data.map((txn) => (
                    <li key={txn.transaction_id} className="transaction-row">
                      <div>
                        <strong>{txn.transaction_id}</strong>
                        <p className="muted">
                          {formatPaymentMethod(txn.payment_method)}
                          {txn.linked_order ? ` · Đơn ${txn.linked_order}` : ''}
                          {txn.timestamp ? ` · ${formatDate(txn.timestamp)}` : ''}
                        </p>
                      </div>
                      <div className="transaction-meta">
                        <strong>{formatPrice(txn.amount_vnd)}</strong>
                        <span className={txn.status === 'Completed' || txn.status === 'Success' ? 'ticket-badge badge-resolved' : 'ticket-badge'}>
                          {txn.status}
                        </span>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : <p className="field-note">Chưa có giao dịch nào được ghi nhận.</p>}
          </section>
        </>}
    </main>
  )
}

export function SupportPage({ session, onExpire }: { session: Session | null; onExpire: (token: string) => void }) {
  const token = session?.access_token
  const tickets = useResource<SupportTicket[]>(token ? '/tickets/me' : '', token, 30_000)
  const orders = useResource<Order[]>(token ? '/orders/me' : '', token)

  const [orderId, setOrderId] = useState('')
  const [issue, setIssue] = useState('')
  const [busy, setBusy] = useState(false)
  const [createdId, setCreatedId] = useState('')
  const [error, setError] = useState('')

  const expired = tickets.error instanceof ApiError && tickets.error.status === 401
  useEffect(() => {
    if (token && expired) onExpire(token)
  }, [expired, token, onExpire])

  if (!token) return <Navigate to="/tai-khoan?next=support" replace />

  async function submitTicket(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = issue.trim()
    if (!trimmed || busy || !token) return
    setError('')
    setCreatedId('')
    setBusy(true)
    try {
      const fullIssue = orderId ? `[Đơn ${orderId}] ${trimmed}` : trimmed
      const { data } = await request<{ ticket_id: string }>('/tickets', {
        method: 'POST',
        token,
        body: { issue: fullIssue },
      })
      setCreatedId(data.ticket_id)
      setIssue('')
      setOrderId('')
      tickets.retry()
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onExpire(token)
        return
      }
      setError('Không thể gửi yêu cầu hỗ trợ. Vui lòng thử lại.')
    } finally {
      setBusy(false)
    }
  }

  const ticketList = [...(tickets.result?.data ?? [])].sort((a, b) =>
    (b.created_at ?? b.created ?? '').localeCompare(a.created_at ?? a.created ?? ''),
  )

  return (
    <main id="noi-dung" className="store-container inner-page support-page">
      <h1>Yêu cầu hỗ trợ</h1>
      <div className="support-layout">
        <section className="profile-card">
          <h2><Send size={17} aria-hidden="true" /> Gửi yêu cầu mới</h2>
          <p className="field-note">Mô tả sự cố về đơn hàng, bảo hành hoặc thanh toán. Các yêu cầu do Trợ lý TechShop tạo cũng sẽ hiển thị tại đây.</p>
          <form className="account-form" onSubmit={submitTicket}>
            <label>
              Liên quan đến đơn hàng (không bắt buộc)
              <select value={orderId} onChange={(e) => setOrderId(e.target.value)}>
                <option value="">Không gắn với đơn hàng cụ thể</option>
                {(orders.result?.data ?? []).map((order) => (
                  <option key={order.order_id} value={order.order_id}>
                    {order.order_id} · {formatDate(order.order_date)} ({formatPrice(order.total_vnd)})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Nội dung cần hỗ trợ
              <textarea
                required
                rows={4}
                maxLength={1000}
                placeholder="Ví dụ: Sản phẩm bị lỗi kỹ thuật, cần kiểm tra hóa đơn, thắc mắc bảo hành..."
                value={issue}
                onChange={(e) => setIssue(e.target.value)}
              />
            </label>
            {createdId && <p className="success-note" role="status"><CheckCircle2 size={17} aria-hidden="true" /> Đã tạo yêu cầu hỗ trợ <strong>{createdId}</strong>.</p>}
            {error && <p className="error-note" role="alert">{error}</p>}
            <button className="button primary" disabled={busy}>{busy ? 'Đang gửi…' : 'Gửi yêu cầu'}</button>
          </form>
        </section>

        <section className="tickets-column" aria-label="Danh sách yêu cầu hỗ trợ">
          {tickets.error ? <PageState title="Không tải được yêu cầu hỗ trợ" message={tickets.error.message} retry={tickets.retry} />
            : tickets.pending ? <PageState title="Đang tải yêu cầu hỗ trợ" />
            : ticketList.length ? (
              <div className="tickets-list">
                {ticketList.map((ticket) => {
                  const statusLower = ticket.status.toLowerCase()
                  const badgeClass = statusLower === 'resolved' || statusLower === 'closed'
                    ? 'ticket-badge badge-resolved'
                    : statusLower === 'in progress'
                      ? 'ticket-badge badge-progress'
                      : 'ticket-badge'
                  return (
                    <article key={ticket.ticket_id} className="order-card ticket-card">
                      <div className="order-header">
                        <div>
                          <h2>{ticket.ticket_id}</h2>
                          <p>{formatDate(ticket.created_at ?? ticket.created ?? '')}</p>
                        </div>
                        <span className={badgeClass}>{formatTicketStatus(ticket.status)}</span>
                      </div>
                      <p className="ticket-issue">{ticket.issue}</p>
                      <dl className="spec-list">
                        {ticket.priority && <div><dt>Độ ưu tiên</dt><dd>{ticket.priority}</dd></div>}
                        {ticket.assigned_to && <div><dt>Phụ trách</dt><dd>{ticket.assigned_to}</dd></div>}
                        {ticket.last_update && <div><dt>Cập nhật gần nhất</dt><dd>{formatDate(ticket.last_update)}</dd></div>}
                        {ticket.resolution && <div><dt>Hướng xử lý</dt><dd>{ticket.resolution}</dd></div>}
                      </dl>
                    </article>
                  )
                })}
              </div>
            ) : (
              <div className="empty-panel">
                <LifeBuoy aria-hidden="true" size={32} strokeWidth={1.5} />
                <h2>Bạn chưa có yêu cầu hỗ trợ nào</h2>
                <p className="muted">Gửi yêu cầu ở biểu mẫu bên cạnh hoặc trò chuyện với Trợ lý TechShop.</p>
              </div>
            )}
        </section>
      </div>
    </main>
  )
}
