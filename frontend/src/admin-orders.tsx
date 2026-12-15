import { useEffect, useRef, useState } from 'react'
import { ClipboardCheck } from 'lucide-react'
import { Link, Navigate } from 'react-router-dom'
import { OrderCard } from './account'
import { ApiError, request, type Order, type Resource, type Session } from './api'
import { PageState } from './storefront'

type Props = { session: Session | null; queue: Resource<Order[]>; onExpire: (token: string) => void }

export function AdminOrdersPage({ session, queue, onExpire }: Props) {
  const [approving, setApproving] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const inFlight = useRef<AbortController | null>(null)
  useEffect(() => () => inFlight.current?.abort(), [])

  if (!session) return <Navigate to="/tai-khoan" replace />
  if (session.role !== 'admin') return <Navigate to="/don-hang" replace />
  const token = session.access_token

  async function approve(orderId: string) {
    if (inFlight.current) return
    const { signal } = inFlight.current = new AbortController()
    setApproving(orderId)
    setNotice('')
    setError('')
    try {
      await request<Order>(`/orders/admin/${encodeURIComponent(orderId)}/approve`, { token, signal, body: {} })
      if (signal.aborted) return
      setNotice(`Đã duyệt đơn ${orderId}.`)
      queue.retry()
    } catch (error) {
      if (signal.aborted) return
      if (error instanceof ApiError && error.status === 401) onExpire(token)
      else if (error instanceof ApiError && [404, 409].includes(error.status)) {
        setError('Đơn hàng này đã thay đổi. Danh sách đang được cập nhật.')
        queue.retry()
      } else setError('Không thể duyệt đơn hàng. Vui lòng thử lại.')
    } finally {
      inFlight.current = null
      if (!signal.aborted) setApproving('')
    }
  }

  return <main id="noi-dung" className="store-container inner-page orders-page">
    <h1>Đơn chờ duyệt</h1>
    <Link className="staff-orders-link" to="/don-hang">Đơn hàng của tôi</Link>
    {notice && <p className="success-note" role="status">{notice}</p>}
    {error && <p className="error-note staff-error" role="alert">{error}</p>}
    {queue.error ? <PageState title="Không tải được đơn chờ duyệt" retry={queue.retry} />
      : queue.pending ? <PageState title="Đang tải đơn chờ duyệt" />
      : queue.result?.data.length ? <div className="orders-list">
        {queue.result.data.map((order) => <OrderCard key={order.order_id} order={order}>
          <div className="staff-order-action">
            <p><strong>{order.customer}</strong><span>{order.payment}</span></p>
            <button className="button primary" type="button" onClick={() => void approve(order.order_id)} disabled={Boolean(approving)}>
              {approving === order.order_id ? 'Đang duyệt…' : 'Duyệt đơn'}
            </button>
          </div>
        </OrderCard>)}
      </div> : <div className="empty-panel">
        <ClipboardCheck size={32} strokeWidth={1.5} aria-hidden="true" />
        <h2>Không có đơn chờ duyệt</h2>
      </div>}
  </main>
}
