import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { CheckCircle2, Package, UserRound } from 'lucide-react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError, request, type Order, type Session, useResource } from './api'
import { awaitingConfirmation, formatDate, formatOrderStatus, formatPrice } from './catalog'
import { PageState } from './storefront'

function signedInDestination(params: URLSearchParams, role: Session['role'] | undefined) {
  switch (params.get('next')) {
    case 'cart': return '/gio-hang'
    case 'chat': return '/'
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

export function OrdersPage({ session, onExpire }: { session: Session | null; onExpire: (token: string) => void }) {
  const token = session?.access_token
  const orders = useResource<Order[]>(token ? '/orders/me' : '', token, 30_000)
  const createdOrder: string | undefined = useLocation().state?.createdOrder
  const expired = orders.error instanceof ApiError && orders.error.status === 401

  useEffect(() => {
    if (token && expired) onExpire(token)
  }, [expired, token, onExpire])

  if (!token) return <Navigate to="/tai-khoan" replace />

  return (
    <main id="noi-dung" className="store-container inner-page orders-page">
      <h1>Đơn hàng của tôi</h1>
      {createdOrder && <p className="success-note" role="status"><CheckCircle2 size={20} aria-hidden="true" /> TechShop đã nhận đơn hàng <strong>{createdOrder}</strong>.</p>}
      {orders.error ? <PageState title="Không tải được đơn hàng" message={orders.error.message} retry={orders.retry} />
        : orders.pending ? <PageState title="Đang tải đơn hàng" />
        : orders.result?.data.length ? <div className="orders-list">
          {[...orders.result.data].sort((a, b) => b.order_date.localeCompare(a.order_date)).map((order) => <OrderCard key={order.order_id} order={order} />)}
        </div> : <div className="empty-panel">
          <Package aria-hidden="true" size={32} strokeWidth={1.5} />
          <h2>Bạn chưa có đơn hàng</h2>
          <Link className="button primary" to="/#san-pham">Xem sản phẩm</Link>
        </div>}
    </main>
  )
}

export function OrderCard({ order, children }: { order: Order; children?: ReactNode }) {
  return (
    <article className="order-card">
      <div className="order-header">
        <div><h2>{order.order_id}</h2><p>{formatDate(order.order_date)}</p></div>
        <span className={order.status === awaitingConfirmation ? 'order-status order-status-pending' : 'order-status'}>{formatOrderStatus(order.status)}</span>
      </div>
      <ul className="order-items">{order.items.map((item, index) => <li key={index}>
        <span>{item.name} <span className="muted">× {item.quantity}</span></span>
        <span>{formatPrice(item.price_vnd * item.quantity)}</span>
      </li>)}</ul>
      <div className="order-total"><span>Tổng cộng</span><strong>{formatPrice(order.total_vnd)}</strong></div>
      {(order.tracking_number || order.estimated_delivery || order.delivery_address || order.contact_phone) && <details>
        <summary>Thông tin giao hàng</summary>
        <dl className="spec-list">
          {order.tracking_number && <div><dt>Mã vận đơn</dt><dd>{order.tracking_number}</dd></div>}
          {order.carrier && <div><dt>Đơn vị vận chuyển</dt><dd>{order.carrier}</dd></div>}
          {order.delivery_address && <div><dt>Địa chỉ</dt><dd>{order.delivery_address}</dd></div>}
          {order.contact_phone && <div><dt>Số điện thoại giao hàng</dt><dd>{order.contact_phone}</dd></div>}
          {order.delivered_date ? <div><dt>Đã giao</dt><dd>{formatDate(order.delivered_date)}</dd></div>
            : order.estimated_delivery && <div><dt>Dự kiến giao</dt><dd>{formatDate(order.estimated_delivery)}</dd></div>}
        </dl>
      </details>}
      {children}
    </article>
  )
}
