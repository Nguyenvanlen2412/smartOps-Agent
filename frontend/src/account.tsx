import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { CheckCircle2, MapPin, Package, RotateCcw, UserRound, XCircle } from 'lucide-react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import {
  ApiError,
  confirmOrderPreview,
  request,
  type Order,
  type OrderPreview,
  type Session,
  useResource,
} from './api'
import {
  awaitingConfirmation,
  formatDate,
  formatOrderStatus,
  formatPaymentMethod,
  formatPrice,
  formatShippingMethod,
  REFUND_METHODS,
  RETURN_REASONS,
} from './catalog'
import { PageState } from './storefront'

function signedInDestination(params: URLSearchParams, role: Session['role'] | undefined) {
  switch (params.get('next')) {
    case 'cart': return '/gio-hang'
    case 'chat': return '/'
    case 'profile': return '/ho-so'
    case 'support': return '/ho-tro'
    default: return role === 'admin' ? '/quan-ly/don-hang' : '/don-hang'
  }
}

export function AccountPage({ session, onLogin }: { session: Session | null; onLogin: (session: Session) => void }) {
  const [params] = useSearchParams()
  const signup = params.get('mode') === 'signup'
  const [registeredEmail, setRegisteredEmail] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const navigate = useNavigate()
  const destination = signedInDestination(params, session?.role)

  if (session) return <Navigate to={destination} replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email')).trim()
    const password = String(form.get('password'))
    setError('')
    setPending(true)
    try {
      if (signup) {
        await request('/auth/signup', { body: {
          name: String(form.get('name')).trim(), email, password,
        } })
        setRegisteredEmail(email)
        const next = new URLSearchParams(params)
        next.delete('mode')
        navigate(`/tai-khoan?${next}`, { replace: true })
      } else {
        const { data } = await request<Session>('/auth/login', { body: { email, password } })
        onLogin(data)
        navigate(signedInDestination(params, data.role), { replace: true })
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setError('Email hoặc mật khẩu không đúng.')
      else if (error instanceof ApiError && error.status === 409) setError('Không thể đăng ký bằng email này.')
      else if (error instanceof ApiError && error.status === 422) setError('Vui lòng kiểm tra các trường thông tin.')
      else setError('Không thể kết nối với máy chủ. Vui lòng thử lại.')
    } finally {
      setPending(false)
    }
  }

  const alternate = new URLSearchParams(params)
  if (signup) alternate.delete('mode')
  else alternate.set('mode', 'signup')

  return (
    <main id="noi-dung" className="store-container inner-page account-page">
      <section className="account-panel">
        <div className="account-icon"><UserRound aria-hidden="true" size={22} /></div>
        <h1>{signup ? 'Tạo tài khoản' : 'Đăng nhập'}</h1>
        {!signup && registeredEmail && <p className="success-note" role="status">Đăng ký thành công. Hãy đăng nhập bằng email vừa đăng ký.</p>}
        <form key={signup ? 'signup' : 'login'} className="account-form" onSubmit={submit}>
          {signup && <label>Họ và tên<input name="name" autoComplete="name" required maxLength={100} /></label>}
          <label>Email<input name="email" type="email" autoComplete={signup ? 'email' : 'username'} defaultValue={signup ? '' : registeredEmail} required maxLength={254} /></label>
          <label>Mật khẩu<input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} required minLength={signup ? 12 : 1} maxLength={1024} /></label>
          {signup && <p className="field-note">Mật khẩu tối thiểu 12 ký tự.</p>}
          {error && <p className="error-note" role="alert">{error}</p>}
          <button className="button primary" disabled={pending}>{pending ? 'Đang xử lý…' : signup ? 'Đăng ký' : 'Đăng nhập'}</button>
        </form>
        <p className="account-switch">{signup ? 'Đã có tài khoản?' : 'Chưa có tài khoản?'} <Link to={`/tai-khoan?${alternate}`} onClick={() => setError('')}>{signup ? 'Đăng nhập' : 'Đăng ký'}</Link></p>
      </section>
    </main>
  )
}

type OrderFilter = 'all' | 'processing' | 'shipping' | 'delivered' | 'closed'

const ORDER_FILTERS: { id: OrderFilter; label: string; match: (status: string) => boolean }[] = [
  { id: 'all', label: 'Tất cả', match: () => true },
  { id: 'processing', label: 'Đang xử lý', match: (s) => [awaitingConfirmation, 'Pending Payment', 'Processing'].includes(s) },
  { id: 'shipping', label: 'Đang giao', match: (s) => ['Shipped', 'In Transit', 'Delayed'].includes(s) },
  { id: 'delivered', label: 'Đã giao', match: (s) => s === 'Delivered' },
  { id: 'closed', label: 'Hủy / Trả hàng', match: (s) => ['Cancelled', 'Return Requested', 'Partially Refunded', 'Refunded'].includes(s) },
]

export function OrdersPage({ session, onExpire }: { session: Session | null; onExpire: (token: string) => void }) {
  const token = session?.access_token
  const orders = useResource<Order[]>(token ? '/orders/me' : '', token, 30_000)
  const createdOrder: string | undefined = useLocation().state?.createdOrder
  const [filter, setFilter] = useState<OrderFilter>('all')
  const [actionNotice, setActionNotice] = useState('')
  const expired = orders.error instanceof ApiError && orders.error.status === 401

  useEffect(() => {
    if (token && expired) onExpire(token)
  }, [expired, token, onExpire])

  if (!token) return <Navigate to="/tai-khoan" replace />

  const allOrders = [...(orders.result?.data ?? [])].sort((a, b) => b.order_date.localeCompare(a.order_date))
  const activeFilter = ORDER_FILTERS.find((item) => item.id === filter) ?? ORDER_FILTERS[0]
  const filteredOrders = allOrders.filter((order) => activeFilter.match(order.status))

  return (
    <main id="noi-dung" className="store-container inner-page orders-page">
      <h1>Đơn hàng của tôi</h1>
      {createdOrder && <p className="success-note" role="status"><CheckCircle2 size={20} aria-hidden="true" /> TechShop đã nhận đơn hàng <strong>{createdOrder}</strong>.</p>}
      {actionNotice && <p className="success-note" role="status"><CheckCircle2 size={20} aria-hidden="true" /> {actionNotice}</p>}
      {orders.result && allOrders.length > 0 && (
        <div className="filter-tabs" role="tablist" aria-label="Lọc theo trạng thái đơn hàng">
          {ORDER_FILTERS.map((tab) => {
            const count = allOrders.filter((order) => tab.match(order.status)).length
            return <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={filter === tab.id}
              className={filter === tab.id ? 'filter-tab active' : 'filter-tab'}
              onClick={() => setFilter(tab.id)}
            >
              {tab.label} <span>({count})</span>
            </button>
          })}
        </div>
      )}
      {orders.error ? <PageState title="Không tải được đơn hàng" message={orders.error.message} retry={orders.retry} />
        : orders.pending ? <PageState title="Đang tải đơn hàng" />
        : allOrders.length ? (
          filteredOrders.length ? <div className="orders-list">
            {filteredOrders.map((order) => (
              <OrderCard key={order.order_id} order={order}>
                <OrderSelfService
                  order={order}
                  token={token}
                  onExpire={onExpire}
                  onUpdated={(message) => {
                    setActionNotice(message)
                    orders.retry()
                  }}
                />
              </OrderCard>
            ))}
          </div> : <div className="empty-panel">
            <Package aria-hidden="true" size={30} strokeWidth={1.5} />
            <h2>Không có đơn hàng ở trạng thái này</h2>
            <button type="button" className="button secondary" onClick={() => setFilter('all')}>Xem tất cả đơn hàng</button>
          </div>
        ) : <div className="empty-panel">
          <Package aria-hidden="true" size={32} strokeWidth={1.5} />
          <h2>Bạn chưa có đơn hàng</h2>
          <Link className="button primary" to="/#san-pham">Xem sản phẩm</Link>
        </div>}
    </main>
  )
}

type SelfServiceMode = 'cancel' | 'update_address' | 'return'

function OrderSelfService({
  order,
  token,
  onExpire,
  onUpdated,
}: {
  order: Order
  token: string
  onExpire: (token: string) => void
  onUpdated: (message: string) => void
}) {
  const canCancel = [awaitingConfirmation, 'Pending Payment', 'Processing'].includes(order.status)
  const canUpdateAddress = !['Delivered', 'Cancelled', 'Return Requested', 'Refunded', 'Partially Refunded'].includes(order.status)
  const canReturn = ['Delivered', 'Shipped', 'In Transit'].includes(order.status)

  const [mode, setMode] = useState<SelfServiceMode | null>(null)
  const [reason, setReason] = useState('')
  const [newAddress, setNewAddress] = useState(order.delivery_address ?? '')
  const [returnCode, setReturnCode] = useState(RETURN_REASONS[0].code)
  const [returnDetails, setReturnDetails] = useState('')
  const [refundMethod, setRefundMethod] = useState(REFUND_METHODS[0].value)
  const [preview, setPreview] = useState<OrderPreview | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const inFlight = useRef<AbortController | null>(null)

  useEffect(() => () => inFlight.current?.abort(), [])

  if (!canCancel && !canUpdateAddress && !canReturn) return null

  function openMode(next: SelfServiceMode) {
    if (busy) return
    if (mode === next) {
      closeForm()
      return
    }
    setMode(next)
    setPreview(null)
    setError('')
    setReason('')
    setNewAddress(order.delivery_address ?? '')
    setReturnCode(RETURN_REASONS[0].code)
    setReturnDetails('')
    setRefundMethod(REFUND_METHODS[0].value)
  }

  function closeForm() {
    setMode(null)
    setPreview(null)
    setError('')
  }

  async function requestPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!mode || inFlight.current) return
    const controller = new AbortController()
    inFlight.current = controller
    const { signal } = controller
    setBusy(true)
    setError('')
    try {
      let result: OrderPreview
      if (mode === 'cancel') {
        const { data } = await request<OrderPreview>(`/orders/${encodeURIComponent(order.order_id)}/cancel`, {
          method: 'POST',
          token,
          signal,
          body: { reason: reason.trim() || 'Khách hàng yêu cầu hủy đơn' },
        })
        result = data
      } else if (mode === 'update_address') {
        if (!newAddress.trim()) {
          setError('Vui lòng nhập địa chỉ giao hàng mới.')
          return
        }
        const { data } = await request<OrderPreview>(`/orders/${encodeURIComponent(order.order_id)}/address`, {
          method: 'PATCH',
          token,
          signal,
          body: { new_address: newAddress.trim() },
        })
        result = data
      } else {
        const selectedReason = RETURN_REASONS.find((item) => item.code === returnCode)?.label ?? returnCode
        const fullReason = returnDetails.trim() ? `${selectedReason}: ${returnDetails.trim()}` : selectedReason
        const { data } = await request<OrderPreview>(`/orders/${encodeURIComponent(order.order_id)}/return`, {
          method: 'POST',
          token,
          signal,
          body: { reason: fullReason, refund_method: refundMethod },
        })
        result = data
      }
      if (!signal.aborted) setPreview(result)
    } catch (err) {
      if (signal.aborted) return
      if (err instanceof ApiError && err.status === 401) {
        onExpire(token)
        return
      }
      setError(err instanceof ApiError ? err.message : 'Không thể tạo bản xem trước. Vui lòng thử lại.')
    } finally {
      inFlight.current = null
      if (!signal.aborted) setBusy(false)
    }
  }

  async function confirmChange() {
    if (!preview || !mode || inFlight.current) return
    const controller = new AbortController()
    inFlight.current = controller
    const { signal } = controller
    setBusy(true)
    setError('')
    try {
      await confirmOrderPreview(preview, token, signal)
      if (signal.aborted) return
      const successLabel = mode === 'cancel'
        ? `Đã hủy đơn hàng ${order.order_id}.`
        : mode === 'update_address'
          ? `Đã cập nhật địa chỉ giao hàng cho đơn ${order.order_id}.`
          : `Đã gửi yêu cầu đổi/trả cho đơn ${order.order_id}.`
      closeForm()
      onUpdated(successLabel)
    } catch (err) {
      if (signal.aborted) return
      if (err instanceof ApiError && err.status === 401) {
        onExpire(token)
        return
      }
      setPreview(null)
      if (err instanceof ApiError && err.status === 410) {
        setError('Bản xem trước đã hết hạn. Vui lòng thực hiện lại.')
      } else if (err instanceof ApiError && err.status === 409) {
        setError('Trạng thái đơn hàng đã thay đổi. Vui lòng tải lại và thử lại.')
      } else {
        setError(err instanceof ApiError ? err.message : 'Không thể xác nhận thay đổi. Vui lòng thử lại.')
      }
    } finally {
      inFlight.current = null
      if (!signal.aborted) setBusy(false)
    }
  }

  return (
    <div className="order-self-service">
      <div className="order-action-bar">
        {canUpdateAddress && (
          <button type="button" className={mode === 'update_address' ? 'button secondary active-action' : 'button secondary'} disabled={busy} onClick={() => openMode('update_address')}>
            <MapPin size={15} aria-hidden="true" /> Đổi địa chỉ
          </button>
        )}
        {canReturn && (
          <button type="button" className={mode === 'return' ? 'button secondary active-action' : 'button secondary'} disabled={busy} onClick={() => openMode('return')}>
            <RotateCcw size={15} aria-hidden="true" /> Yêu cầu đổi / trả
          </button>
        )}
        {canCancel && (
          <button type="button" className={mode === 'cancel' ? 'button danger active-action' : 'button danger'} disabled={busy} onClick={() => openMode('cancel')}>
            <XCircle size={15} aria-hidden="true" /> Hủy đơn
          </button>
        )}
      </div>

      {mode && !preview && (
        <form className="order-action-panel" onSubmit={requestPreview}>
          {mode === 'cancel' && (
            <label>
              Lý do hủy đơn (không bắt buộc)
              <input maxLength={300} placeholder="Ví dụ: Đổi ý, muốn đặt sản phẩm khác..." value={reason} onChange={(e) => setReason(e.target.value)} />
            </label>
          )}
          {mode === 'update_address' && (
            <label>
              Địa chỉ giao hàng mới
              <input required maxLength={300} placeholder="Nhập địa chỉ mới" value={newAddress} onChange={(e) => setNewAddress(e.target.value)} />
            </label>
          )}
          {mode === 'return' && <>
            <label>
              Lý do đổi / trả theo chính sách TechShop
              <select value={returnCode} onChange={(e) => setReturnCode(e.target.value)}>
                {RETURN_REASONS.map((item) => <option key={item.code} value={item.code}>{item.label}</option>)}
              </select>
            </label>
            <label>
              Mô tả chi tiết tình trạng sản phẩm (không bắt buộc)
              <input maxLength={300} placeholder="Ví dụ: Tai nghe bị rè một bên, còn nguyên hộp..." value={returnDetails} onChange={(e) => setReturnDetails(e.target.value)} />
            </label>
            <label>
              Phương thức hoàn tiền mong muốn
              <select value={refundMethod} onChange={(e) => setRefundMethod(e.target.value)}>
                {REFUND_METHODS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
              </select>
            </label>
          </>}
          {error && <p className="error-note" role="alert">{error}</p>}
          <div className="order-action-buttons">
            <button type="submit" className="button primary" disabled={busy}>{busy ? 'Đang kiểm tra…' : 'Xem trước thay đổi'}</button>
            <button type="button" className="button secondary" disabled={busy} onClick={closeForm}>Đóng</button>
          </div>
        </form>
      )}

      {mode && preview && (
        <div className="order-action-panel order-action-confirm" role="region" aria-label="Xác nhận thay đổi đơn hàng">
          <strong>
            {mode === 'cancel' ? 'Xác nhận hủy đơn hàng' : mode === 'update_address' ? 'Xác nhận đổi địa chỉ giao hàng' : 'Xác nhận yêu cầu đổi / trả hàng'}
          </strong>
          <dl className="spec-list">
            <div><dt>Đơn hàng</dt><dd>{order.order_id} ({formatOrderStatus(order.status)})</dd></div>
            {preview.change.action === 'update_address' && <>
              {preview.change.current_address && <div><dt>Địa chỉ cũ</dt><dd>{preview.change.current_address}</dd></div>}
              <div><dt>Địa chỉ mới</dt><dd>{preview.change.new_address}</dd></div>
            </>}
            {preview.change.action === 'cancel' && preview.change.reason && (
              <div><dt>Lý do hủy</dt><dd>{preview.change.reason}</dd></div>
            )}
            {preview.change.action === 'return' && <>
              <div><dt>Lý do trả</dt><dd>{preview.change.reason}</dd></div>
              {preview.change.refund_method && <div><dt>Hoàn tiền</dt><dd>{preview.change.refund_method}</dd></div>}
            </>}
          </dl>
          {error && <p className="error-note" role="alert">{error}</p>}
          <div className="order-action-buttons">
            <button type="button" className={mode === 'cancel' ? 'button danger-solid' : 'button primary'} disabled={busy} onClick={confirmChange}>
              {busy ? 'Đang áp dụng…' : 'Xác nhận áp dụng'}
            </button>
            <button type="button" className="button secondary" disabled={busy} onClick={() => { setPreview(null); setError('') }}>Quay lại</button>
          </div>
        </div>
      )}
    </div>
  )
}

export function OrderCard({ order, children }: { order: Order; children?: ReactNode }) {
  const statusClass = order.status === awaitingConfirmation
    ? 'order-status order-status-pending'
    : order.status === 'Cancelled'
      ? 'order-status order-status-cancelled'
      : order.status === 'Delivered'
        ? 'order-status order-status-delivered'
        : 'order-status'

  const hasExtraDetails = Boolean(
    order.tracking_number || order.estimated_delivery || order.delivery_address || order.contact_phone
    || order.payment || order.note || order.cancellation_reason || order.return_reason || order.refund_status
  )

  return (
    <article className="order-card">
      <div className="order-header">
        <div><h2>{order.order_id}</h2><p>{formatDate(order.order_date)}</p></div>
        <span className={statusClass}>{formatOrderStatus(order.status)}</span>
      </div>
      <ul className="order-items">{order.items.map((item, index) => <li key={index}>
        <span>{item.name} <span className="muted">× {item.quantity}</span></span>
        <span>{formatPrice(item.price_vnd * item.quantity)}</span>
      </li>)}</ul>
      {Boolean(order.shipping_fee_vnd) && (
        <div className="order-subtotal">
          <span>Phí vận chuyển ({formatShippingMethod(order.shipping_method)})</span>
          <span>{formatPrice(order.shipping_fee_vnd ?? 0)}</span>
        </div>
      )}
      <div className="order-total"><span>Tổng cộng</span><strong>{formatPrice(order.total_vnd)}</strong></div>
      {hasExtraDetails && <details>
        <summary>Thông tin giao hàng &amp; thanh toán</summary>
        <dl className="spec-list">
          {order.payment && <div><dt>Thanh toán</dt><dd>{formatPaymentMethod(order.payment)}</dd></div>}
          {order.shipping_method && <div><dt>Vận chuyển</dt><dd>{formatShippingMethod(order.shipping_method)}</dd></div>}
          {order.tracking_number && <div><dt>Mã vận đơn</dt><dd>{order.tracking_number}</dd></div>}
          {order.carrier && <div><dt>Đơn vị vận chuyển</dt><dd>{order.carrier}</dd></div>}
          {order.delivery_address && <div><dt>Địa chỉ</dt><dd>{order.delivery_address}</dd></div>}
          {order.contact_phone && <div><dt>Số điện thoại giao hàng</dt><dd>{order.contact_phone}</dd></div>}
          {order.delivered_date ? <div><dt>Đã giao</dt><dd>{formatDate(order.delivered_date)}</dd></div>
            : order.estimated_delivery && <div><dt>Dự kiến giao</dt><dd>{formatDate(order.estimated_delivery)}</dd></div>}
          {order.note && <div><dt>Ghi chú</dt><dd>{order.note}</dd></div>}
          {order.cancellation_reason && <div><dt>Lý do hủy</dt><dd>{order.cancellation_reason}</dd></div>}
          {order.return_reason && <div><dt>Lý do trả hàng</dt><dd>{order.return_reason}</dd></div>}
          {order.return_status && <div><dt>Tình trạng trả</dt><dd>{order.return_status}</dd></div>}
          {order.refund_status && <div><dt>Hoàn tiền</dt><dd>{order.refund_status}</dd></div>}
        </dl>
      </details>}
      {children}
    </article>
  )
}
