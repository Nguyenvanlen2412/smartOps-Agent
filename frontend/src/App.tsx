import { useCallback, useEffect, useState } from 'react'
import { Bell, LifeBuoy, LogOut, Package, ShoppingBag, UserRound, Zap } from 'lucide-react'
import { Link, Route, Routes, useLocation } from 'react-router-dom'
import { AccountPage, OrdersPage } from './account'
import { AdminOrdersPage } from './admin-orders'
import { ApiError, request, type Order, type Product, type Session, useResource } from './api'
import { CartPage, type CartLine } from './cart'
import { categoryInfo, sortCategories } from './catalog'
import { ChatWidget } from './chat'
import { ProfilePage, SupportPage } from './profile'
import { CatalogPage, PageState, ProductPage, SiteSearch } from './storefront'

function readStorage<T>(storage: Storage, key: string, fallback: T): T {
  try {
    return JSON.parse(storage.getItem(key) ?? 'null') ?? fallback
  } catch {
    return fallback
  }
}

function readCart(): CartLine[] {
  const saved = readStorage<CartLine[]>(localStorage, 'techshop-cart', [])
  if (saved.length > 0) return saved
  return readStorage<CartLine[]>(sessionStorage, 'techshop-cart', [])
}

function Brand() {
  return <Link className="brand" to="/" aria-label="TechShop · Trang chủ">
    <span className="brand-mark"><Zap aria-hidden="true" size={21} fill="currentColor" strokeWidth={1.6} /></span>
    <span>Tech<span className="brand-accent">Shop</span></span>
  </Link>
}

export default function App() {
  const [session, setSession] = useState(() => readStorage<Session | null>(sessionStorage, 'techshop-session', null))
  const [cart, setCart] = useState<CartLine[]>(readCart)
  const [notice, setNotice] = useState('')
  const [chatOpen, setChatOpen] = useState(false)
  const [orderRevision, setOrderRevision] = useState(0)
  const { pathname, search, hash } = useLocation()
  const params = new URLSearchParams(search)
  const currentCategory = pathname === '/' ? params.get('category') ?? '' : null
  const currentQuery = pathname === '/' ? params.get('q') ?? '' : ''
  const categories = useResource<string[]>('/products/categories')
  const staffToken = session?.role === 'admin' ? session.access_token : undefined
  const queue = useResource<Order[]>(staffToken ? '/orders/admin/pending' : '', staffToken, 30_000)
  const pendingCount = queue.result?.data.length ?? 0
  const queueExpired = queue.error instanceof ApiError && queue.error.status === 401
  const availableCategories = sortCategories(categories.result?.data ?? [])
  const cartSize = cart.reduce((count, line) => count + line.quantity, 0)

  useEffect(() => {
    if (session) sessionStorage.setItem('techshop-session', JSON.stringify(session))
    else sessionStorage.removeItem('techshop-session')
  }, [session])

  useEffect(() => {
    try {
      localStorage.setItem('techshop-cart', JSON.stringify(cart))
      sessionStorage.removeItem('techshop-cart')
    } catch {
      sessionStorage.setItem('techshop-cart', JSON.stringify(cart))
    }
  }, [cart])

  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  useEffect(() => {
    if (!hash) return
    const frame = requestAnimationFrame(() => document.getElementById(hash.slice(1))?.scrollIntoView())
    return () => cancelAnimationFrame(frame)
  }, [hash, pathname, search])

  const expire = useCallback((token: string) => {
    setSession((current) => current?.access_token === token ? null : current)
  }, [])

  useEffect(() => {
    if (staffToken && queueExpired) expire(staffToken)
  }, [staffToken, queueExpired, expire])

  async function signOut() {
    if (!session) return
    const token = session.access_token
    expire(token)
    setNotice('')
    try {
      await request('/auth/logout', { token, body: {} })
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) setNotice('Đã đăng xuất trên trình duyệt. Máy chủ chưa xác nhận kết thúc phiên.')
    }
  }

  function addToCart(product: Product) {
    const existing = cart.find((line) => line.product.product_id === product.product_id)
    if ((existing?.quantity ?? 0) >= product.stock_quantity) return false
    setCart((current) => existing
      ? current.map((line) => line.product.product_id === product.product_id ? { product, quantity: line.quantity + 1 } : line)
      : [...current, { product, quantity: 1 }])
    return true
  }

  function updateQuantity(id: string, quantity: number) {
    setCart((current) => quantity <= 0
      ? current.filter((line) => line.product.product_id !== id)
      : current.map((line) => line.product.product_id === id ? { ...line, quantity: Math.min(quantity, line.product.stock_quantity) } : line))
  }

  return (
    <>
      <a className="skip-link" href="#noi-dung">Chuyển đến nội dung</a>
      <header className="site-header">
        <div className="store-container header-main">
          <Brand />
          <SiteSearch key={currentQuery} currentQuery={currentQuery} />
          <nav className="header-actions" aria-label="Tài khoản và giỏ hàng">
            {staffToken ? <Link className="staff-queue-nav" to="/quan-ly/don-hang" aria-label={pendingCount ? `${pendingCount} đơn chờ duyệt` : 'Đơn chờ duyệt'} aria-current={pathname === '/quan-ly/don-hang' ? 'page' : undefined}>
              <Bell aria-hidden="true" size={20} /><span>Đơn chờ duyệt</span>{pendingCount > 0 && <b className="cart-count">{pendingCount}</b>}
            </Link> : <Link to="/don-hang" aria-label="Đơn hàng" aria-current={pathname === '/don-hang' ? 'page' : undefined}><Package aria-hidden="true" size={20} /><span>Đơn hàng</span></Link>}
            {session && <Link to="/ho-tro" aria-label="Hỗ trợ" aria-current={pathname === '/ho-tro' ? 'page' : undefined}><LifeBuoy aria-hidden="true" size={19} /><span>Hỗ trợ</span></Link>}
            {session && <Link to="/ho-so" aria-label="Hồ sơ" aria-current={pathname === '/ho-so' ? 'page' : undefined}><UserRound aria-hidden="true" size={19} /><span>Hồ sơ</span></Link>}
            {session
              ? <button onClick={signOut} aria-label="Đăng xuất"><LogOut aria-hidden="true" size={19} /><span>Đăng xuất</span></button>
              : <Link to="/tai-khoan" aria-label="Đăng nhập" aria-current={pathname === '/tai-khoan' ? 'page' : undefined}><UserRound aria-hidden="true" size={20} /><span>Đăng nhập</span></Link>}
            <Link className="cart-nav" to="/gio-hang" aria-label={cartSize ? `Giỏ hàng, ${cartSize} sản phẩm` : 'Giỏ hàng'} aria-current={pathname === '/gio-hang' ? 'page' : undefined}>
              <ShoppingBag aria-hidden="true" size={20} /><span>Giỏ hàng</span>{cartSize > 0 && <b className="cart-count">{cartSize}</b>}
            </Link>
          </nav>
        </div>
        <div className="category-bar">
          <nav className="store-container category-nav" aria-label="Danh mục sản phẩm">
            {['', ...availableCategories].map((category) => {
              const { label, icon: Icon } = categoryInfo(category)
              const selected = category === currentCategory && !currentQuery
              return <Link key={category} to={category ? `/?${new URLSearchParams({ category })}#san-pham` : '/'} aria-current={selected ? 'page' : undefined}>
                <Icon size={17} strokeWidth={1.8} aria-hidden="true" />{label}
              </Link>
            })}
          </nav>
        </div>
      </header>
      {notice && <p className="store-container form-message" role="status">{notice}</p>}
      <Routes>
        <Route path="/" element={<CatalogPage />} />
        <Route path="/san-pham/:productId" element={<ProductPage addToCart={addToCart} />} />
        <Route path="/tai-khoan" element={<AccountPage session={session} onLogin={(value) => {
          setNotice('')
          setSession(value)
          if (params.get('next') === 'chat') setChatOpen(true)
        }} />} />
        <Route path="/don-hang" element={<OrdersPage key={orderRevision} session={session} onExpire={expire} />} />
        <Route path="/ho-so" element={<ProfilePage session={session} onExpire={expire} />} />
        <Route path="/ho-tro" element={<SupportPage session={session} onExpire={expire} />} />
        <Route path="/quan-ly/don-hang" element={<AdminOrdersPage key={staffToken} session={session} queue={queue} onExpire={expire} />} />
        <Route path="/gio-hang" element={<CartPage key={session?.access_token ?? 'guest'} cart={cart} session={session} updateQuantity={updateQuantity} onExpire={expire} onOrdered={() => {
          setCart([])
          if (staffToken) queue.retry()
        }} />} />
        <Route path="*" element={<main id="noi-dung" className="store-container inner-page">
          <PageState title="Trang không tồn tại" />
          <Link to="/" className="button secondary">Về trang chủ</Link>
        </main>} />
      </Routes>
      <footer className="site-footer">
        <div className="store-container footer-main">
          <Brand />
          <div className="footer-links">
            <Link to="/#san-pham">Danh mục sản phẩm</Link>
            <Link to="/don-hang">Đơn hàng</Link>
            <Link to="/ho-tro">Hỗ trợ</Link>
            <Link to="/ho-so">Hồ sơ</Link>
          </div>
        </div>
      </footer>
      <ChatWidget session={session} open={chatOpen} onOpen={setChatOpen} onExpire={expire} onOrderChanged={() => {
        setOrderRevision((value) => value + 1)
        if (staffToken) queue.retry()
      }} />
    </>
  )
}
