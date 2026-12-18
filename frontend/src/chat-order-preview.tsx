import { useEffect, useRef, useState } from 'react'
import { ClipboardList } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError, confirmOrderPreview, type Order, type OrderChange, type OrderPreview } from './api'
import { formatOrderStatus, formatPaymentMethod, formatPrice, formatShippingMethod } from './catalog'

const titles: Record<OrderChange['action'], string> = {
  create: 'Đặt hàng',
  cancel: 'Hủy đơn hàng',
  update_address: 'Đổi địa chỉ giao hàng',
  return: 'Yêu cầu trả hàng',
}

function PreviewDetails({ change }: { change: OrderChange }) {
  if (change.action === 'create') {
    return <>
      <ul className="chat-preview-items">{change.items.map((item, index) => <li key={index}>
        <span>{item.name} × {item.quantity}</span><strong>{formatPrice(item.price_vnd * item.quantity)}</strong>
      </li>)}</ul>
      <dl className="chat-preview-details">
        {change.shipping_method && <div><dt>Vận chuyển</dt><dd>{formatShippingMethod(change.shipping_method)} ({change.shipping_fee_vnd ? formatPrice(change.shipping_fee_vnd) : 'Miễn phí'})</dd></div>}
        <div><dt>Tổng cộng</dt><dd><strong>{formatPrice(change.total_vnd)}</strong></dd></div>
        <div><dt>Địa chỉ giao</dt><dd>{change.delivery_address || 'Chưa có địa chỉ'}</dd></div>
        <div><dt>Số điện thoại giao hàng</dt><dd>{change.contact_phone}</dd></div>
        <div><dt>Thanh toán</dt><dd>{formatPaymentMethod(change.payment)}</dd></div>
      </dl>
    </>
  }

  return <dl className="chat-preview-details">
    <div><dt>Đơn hàng</dt><dd>{change.order_id}</dd></div>
    <div><dt>Trạng thái</dt><dd>{formatOrderStatus(change.current_status)}</dd></div>
    {change.action === 'update_address' ? <>
      {change.current_address && <div><dt>Địa chỉ hiện tại</dt><dd>{change.current_address}</dd></div>}
      <div><dt>Địa chỉ mới</dt><dd>{change.new_address}</dd></div>
    </> : <>
      {change.reason && <div><dt>Lý do</dt><dd>{change.reason}</dd></div>}
      {change.action === 'return' && change.refund_method && <div><dt>Hoàn tiền</dt><dd>{change.refund_method}</dd></div>}
    </>}
  </dl>
}

type PreviewProps = {
  preview: OrderPreview
  token: string
  onExpire: (token: string) => void
  onOrderChanged: () => void
  onClose: () => void
}

export function ChatOrderPreview({ preview, token, onExpire, onOrderChanged, onClose }: PreviewProps) {
  const [decision, setDecision] = useState<'ignored' | 'unavailable'>()
  const [order, setOrder] = useState<Order>()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const inFlight = useRef<AbortController | null>(null)

  useEffect(() => () => inFlight.current?.abort(), [])

  async function confirm() {
    if (inFlight.current || decision || order) return
    const controller = new AbortController()
    inFlight.current = controller
    const { signal } = controller
    setPending(true)
    setError('')
    try {
      const { data } = await confirmOrderPreview(preview, token, signal)
      if (signal.aborted) return
      setOrder(data)
      onOrderChanged()
    } catch (error) {
      if (signal.aborted) return
      if (error instanceof ApiError) {
        if (error.status === 401) {
          onExpire(token)
          return
        }
        if ([400, 403, 404, 409, 410, 422].includes(error.status)) {
          setDecision('unavailable')
          setError(error.status === 410 ? 'Bản xem trước đã hết hạn. Hãy gửi yêu cầu mới.' : 'Yêu cầu không còn khả dụng. Hãy kiểm tra đơn hàng hoặc gửi yêu cầu mới.')
          return
        }
      }
      setError('Chưa xác minh được kết quả. Bạn có thể xác nhận lại hoặc kiểm tra đơn hàng.')
    } finally {
      inFlight.current = null
      if (!signal.aborted) setPending(false)
    }
  }

  return <article className="chat-preview">
    <h3><ClipboardList size={17} aria-hidden="true" />{titles[preview.change.action]}</h3>
    <PreviewDetails change={preview.change} />
    {error && <p className="chat-error" role="alert">{error}</p>}
    {order ? <p className="chat-preview-result" role="status">{preview.change.action === 'create' ? 'TechShop đã nhận đơn' : 'Đã áp dụng yêu cầu cho đơn'} <strong>{order.order_id}</strong> · {formatOrderStatus(order.status)}. <Link to="/don-hang" onClick={onClose}>Xem đơn hàng</Link></p>
      : decision === 'ignored' ? <p className="chat-preview-result" role="status">Đã bỏ qua yêu cầu.</p>
      : !decision && <div className="chat-preview-actions">
        <button type="button" className="button primary" disabled={pending} onClick={confirm}>{pending ? 'Đang xác nhận…' : 'Xác nhận'}</button>
        <button type="button" className="button secondary" disabled={pending} onClick={() => { setDecision('ignored'); setError('') }}>Bỏ qua</button>
      </div>}
  </article>
}
