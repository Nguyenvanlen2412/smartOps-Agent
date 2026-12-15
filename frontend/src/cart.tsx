import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError, confirmOrderPreview, request, type CheckoutChange, type OrderPreview, type Product, type Session } from './api'
import { formatPrice } from './catalog'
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
  const [preview, setPreview] = useState<OrderPreview<CheckoutChange>>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const pendingRequest = useRef<AbortController | null>(null)
  const navigate = useNavigate()
  const total = cart.reduce((sum, { product, quantity }) => sum + product.price_vnd * quantity, 0)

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
        const { data } = await request<OrderPreview<CheckoutChange>>('/orders', { token, signal, body: {
          items: cart.map(({ product, quantity }) => ({ product_id: product.product_id, quantity })),
          payment: 'Cash on Delivery (COD)',
          delivery_address: address.trim(),
          contact_phone: contactPhone.trim(),
        } })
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
            <p className="checkout-address">{preview.change.delivery_address}</p>
            <p className="checkout-address">Số điện thoại giao hàng <strong>{preview.change.contact_phone}</strong></p>
          </> : session && <>
            <label>Địa chỉ giao hàng<input name="address" autoComplete="street-address" required maxLength={300} value={address} onChange={(event) => setAddress(event.target.value)} /></label>
            <label>Số điện thoại giao hàng<input type="tel" name="contact_phone" autoComplete="tel" required maxLength={32} value={contactPhone} onChange={(event) => setContactPhone(event.target.value)} /></label>
          </>}
          <p className="field-note">Đơn hàng thử nghiệm · Thanh toán khi nhận hàng</p>
          <div className="order-total"><span>{preview ? 'Tổng cộng' : 'Tạm tính'}</span><strong>{formatPrice(preview?.change.total_vnd ?? total)}</strong></div>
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
