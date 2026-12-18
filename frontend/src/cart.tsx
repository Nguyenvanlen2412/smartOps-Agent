import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError, confirmOrderPreview, request, type CheckoutChange, type OrderPreview, type Product, type Session } from './api'
import {
  calculateShippingFee,
  formatPaymentMethod,
  formatPrice,
  formatShippingMethod,
  PAYMENT_METHODS,
  SHIPPING_OPTIONS,
  type ShippingMethod,
} from './catalog'
import { ProductImage } from './storefront'

export type CartLine = { product: Product; quantity: number }

type CartProps = {
  cart: CartLine[]
  session: Session | null
  updateQuantity: (id: string, quantity: number) => void
  onExpire: (token: string) => void
  onOrdered: () => void
}

export function CartPage({ cart, session, updateQuantity, onExpire, onOrdered }: CartProps) {
  const [address, setAddress] = useState('')
  const [contactPhone, setContactPhone] = useState('')
  const [shippingMethod, setShippingMethod] = useState<ShippingMethod>('Standard')
  const [payment, setPayment] = useState(PAYMENT_METHODS[0].value)
  const [note, setNote] = useState('')
  const [preview, setPreview] = useState<OrderPreview<CheckoutChange>>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const pendingRequest = useRef<AbortController | null>(null)
  const navigate = useNavigate()
  const subtotal = cart.reduce((sum, { product, quantity }) => sum + product.price_vnd * quantity, 0)
  const shippingFee = calculateShippingFee(subtotal, shippingMethod)
  const total = subtotal + shippingFee

  useEffect(() => () => pendingRequest.current?.abort(), [])

  async function checkout(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!session || pendingRequest.current) return
    if (!address.trim()) {
      setError('Vui lòng nhập địa chỉ giao hàng.')
      return
    }
    const token = session.access_token
    const controller = new AbortController()
    pendingRequest.current = controller
    const { signal } = controller
    setError('')
    setBusy(true)
    try {
      if (preview) {
        const { data } = await confirmOrderPreview(preview, token, signal)
        if (signal.aborted) return
        onOrdered()
        navigate('/don-hang', { replace: true, state: { createdOrder: data.order_id } })
      } else {
        const body: Record<string, unknown> = {
          items: cart.map(({ product, quantity }) => ({ product_id: product.product_id, quantity })),
          payment,
          shipping_method: shippingMethod,
          delivery_address: address.trim(),
          contact_phone: contactPhone.trim(),
        }
        if (note.trim()) body.note = note.trim()
        const { data } = await request<OrderPreview<CheckoutChange>>('/orders', { token, signal, body })
        if (!signal.aborted) setPreview(data)
      }
    } catch (error) {
      if (signal.aborted) return
      if (error instanceof ApiError && error.status === 401) {
        onExpire(token)
      } else if (error instanceof ApiError && error.status === 422 && !preview) {
        setError('Số điện thoại giao hàng cần có từ 8 đến 15 chữ số, có thể bắt đầu bằng dấu +.')
      } else if (error instanceof ApiError && [404, 409, 410].includes(error.status)) {
        setPreview(undefined)
        setError(error.status === 410 ? 'Bản xem trước đã hết hạn. Vui lòng kiểm tra lại đơn hàng.' : 'Sản phẩm hoặc số lượng đã thay đổi. Vui lòng kiểm tra giỏ hàng.')
      } else {
        setError('Không thể xử lý đơn hàng. Vui lòng thử lại.')
      }
    } finally {
      pendingRequest.current = null
      if (!signal.aborted) setBusy(false)
    }
  }

  const displayedSubtotal = preview?.change.subtotal_vnd ?? subtotal
  const displayedShippingFee = preview?.change.shipping_fee_vnd ?? shippingFee
  const displayedTotal = preview?.change.total_vnd ?? total

  return (
    <main id="noi-dung" className="store-container inner-page cart-page">
      <h1>Giỏ hàng</h1>
      {!cart.length ? <div className="empty-panel">
        <ShoppingBag size={34} strokeWidth={1.5} aria-hidden="true" />
        <h2>Giỏ hàng của bạn đang trống</h2>
        <Link to="/#san-pham" className="button primary">Xem sản phẩm</Link>
      </div> : <div className="cart-layout">
        <ul className="cart-items">{cart.map(({ product, quantity }) => <li className="cart-item" key={product.product_id}>
          <Link className="cart-thumb" aria-label={product.name} to={`/san-pham/${encodeURIComponent(product.product_id)}`}><ProductImage product={product} /></Link>
          <div className="cart-product"><Link to={`/san-pham/${encodeURIComponent(product.product_id)}`}>{product.name}</Link><span>{formatPrice(product.price_vnd)}</span></div>
          <div className="cart-controls">
            <div className="quantity-control">
              <button type="button" aria-label={`Giảm số lượng ${product.name}`} disabled={busy || Boolean(preview) || quantity <= 1} onClick={() => updateQuantity(product.product_id, quantity - 1)}><Minus size={14} aria-hidden="true" /></button>
              <span>{quantity}</span>
              <button type="button" aria-label={`Tăng số lượng ${product.name}`} disabled={busy || Boolean(preview) || quantity >= product.stock_quantity} onClick={() => updateQuantity(product.product_id, quantity + 1)}><Plus size={14} aria-hidden="true" /></button>
            </div>
            <button className="icon-button" type="button" aria-label={`Xóa ${product.name}`} disabled={busy || Boolean(preview)} onClick={() => updateQuantity(product.product_id, 0)}><Trash2 size={18} aria-hidden="true" /></button>
          </div>
        </li>)}</ul>
        <form className="checkout" onSubmit={checkout}>
          <h2>{preview ? 'Xác nhận đơn hàng' : 'Thông tin đặt hàng'}</h2>
          {preview ? <>
            <ul className="order-items">{preview.change.items.map((item, index) => <li key={index}><span>{item.name} × {item.quantity}</span><span>{formatPrice(item.price_vnd * item.quantity)}</span></li>)}</ul>
            <dl className="spec-list checkout-summary">
              <div><dt>Địa chỉ giao</dt><dd>{preview.change.delivery_address}</dd></div>
              <div><dt>Số điện thoại</dt><dd>{preview.change.contact_phone}</dd></div>
              <div><dt>Vận chuyển</dt><dd>{formatShippingMethod(preview.change.shipping_method)}</dd></div>
              <div><dt>Thanh toán</dt><dd>{formatPaymentMethod(preview.change.payment)}</dd></div>
              {preview.change.note && <div><dt>Ghi chú</dt><dd>{preview.change.note}</dd></div>}
            </dl>
          </> : session && <>
            <label>Địa chỉ giao hàng<input name="address" autoComplete="street-address" required maxLength={300} placeholder="Số nhà, đường, quận/huyện, tỉnh/thành phố" value={address} onChange={(event) => setAddress(event.target.value)} /></label>
            <label>Số điện thoại giao hàng<input type="tel" name="contact_phone" autoComplete="tel" required maxLength={32} placeholder="0901 234 567" value={contactPhone} onChange={(event) => setContactPhone(event.target.value)} /></label>
            <fieldset className="option-group">
              <legend>Hình thức vận chuyển</legend>
              {SHIPPING_OPTIONS.map((option) => {
                const fee = calculateShippingFee(subtotal, option.value)
                return <label key={option.value} className={shippingMethod === option.value ? 'option-card selected' : 'option-card'}>
                  <input type="radio" name="shipping_method" value={option.value} checked={shippingMethod === option.value} onChange={() => setShippingMethod(option.value)} />
                  <span className="option-body">
                    <strong>{option.label}</strong>
                    <small>{option.eta}</small>
                  </span>
                  <span className="option-price">{fee === 0 ? 'Miễn phí' : formatPrice(fee)}</span>
                </label>
              })}
            </fieldset>
            <label>
              Phương thức thanh toán
              <select name="payment" value={payment} onChange={(event) => setPayment(event.target.value)}>
                {PAYMENT_METHODS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
              </select>
            </label>
            <label>Ghi chú giao hàng (không bắt buộc)<input name="note" maxLength={300} placeholder="Ví dụ: Giao giờ hành chính" value={note} onChange={(event) => setNote(event.target.value)} /></label>
          </>}
          <div className="checkout-totals">
            <div className="order-subtotal"><span>Tạm tính</span><span>{formatPrice(displayedSubtotal)}</span></div>
            <div className="order-subtotal"><span>Phí vận chuyển</span><span>{displayedShippingFee === 0 ? 'Miễn phí' : formatPrice(displayedShippingFee)}</span></div>
            <div className="order-total"><span>Tổng cộng</span><strong>{formatPrice(displayedTotal)}</strong></div>
          </div>
          {error && <p className="error-note" role="alert">{error}</p>}
          {session ? <>
            <button className="button primary" disabled={busy}>{busy ? 'Đang xử lý…' : preview ? 'Xác nhận đặt hàng' : 'Kiểm tra đơn hàng'}</button>
            {preview && <button className="button secondary" type="button" disabled={busy} onClick={() => { setPreview(undefined); setError('') }}>Chỉnh sửa đơn hàng</button>}
          </> : <Link className="button primary" to="/tai-khoan?next=cart">Đăng nhập để đặt hàng</Link>}
        </form>
      </div>}
    </main>
  )
}
