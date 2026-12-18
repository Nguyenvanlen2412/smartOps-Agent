import { useState, type FormEvent } from 'react'
import { ChevronDown, ChevronLeft, ChevronRight, Package, RotateCcw, Search, ShoppingBag, SlidersHorizontal } from 'lucide-react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ApiError, type Product, useResource } from './api'
import { categoryInfo, formatPrice, PRICE_RANGES } from './catalog'

const PAGE_SIZE = 8

export function ProductImage({ product }: { product: Product }) {
  const Icon = categoryInfo(product.category).icon

  return (
    <div className="product-image">
      {product.image_url
        ? <img src={product.image_url} alt="" loading="lazy" />
        : <Icon aria-hidden="true" size={54} strokeWidth={1.3} />}
    </div>
  )
}

export function PageState({ title, message, retry }: { title: string; message?: string; retry?: () => void }) {
  return (
    <div className="page-state" role={retry ? 'alert' : 'status'}>
      <Package aria-hidden="true" size={28} strokeWidth={1.5} />
      <h2>{title}</h2>
      {message && <p>{message}</p>}
      {retry && <button className="button secondary" onClick={retry}>Thử lại</button>}
    </div>
  )
}

export function SiteSearch({ currentQuery }: { currentQuery: string }) {
  const [value, setValue] = useState(currentQuery)
  const navigate = useNavigate()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const query = value.trim()
    const search = query ? `?${new URLSearchParams({ q: query })}` : ''
    navigate(`/${search}#san-pham`)
  }

  return (
    <form className="site-search" role="search" onSubmit={submit}>
      <Search aria-hidden="true" size={18} />
      <input aria-label="Tìm sản phẩm" type="search" placeholder="Tìm laptop, điện thoại, phụ kiện…" value={value} onChange={(event) => setValue(event.target.value)} />
      <button type="submit" aria-label="Tìm kiếm">Tìm kiếm</button>
    </form>
  )
}

function ProductCard({ product }: { product: Product }) {
  return (
    <article className="product-card">
      <Link to={`/san-pham/${encodeURIComponent(product.product_id)}`} className="product-link">
        <ProductImage product={product} />
        <div className="product-info">
          <span className="product-category">{categoryInfo(product.category).label}</span>
          <h3>{product.name}</h3>
          <div className="product-meta">
            <strong className="price">{formatPrice(product.price_vnd)}</strong>
            <span className={product.stock_quantity > 0 ? 'in-stock' : 'muted'}>{product.stock_quantity > 0 ? 'Còn hàng' : 'Hết hàng'}</span>
          </div>
        </div>
      </Link>
    </article>
  )
}

export function CatalogPage() {
  const [params, setParams] = useSearchParams()
  const category = params.get('category') ?? ''
  const query = params.get('q')?.trim() ?? ''
  const sort = params.get('sort') ?? ''
  const priceRange = params.get('price') ?? ''
  const stockOnly = params.get('stock') === '1'
  const requestedPage = Number(params.get('page'))
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? Math.min(requestedPage, 100_000) : 1
  const selectedPrice = PRICE_RANGES.find((range) => range.value === priceRange)
  const apiParams = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String((page - 1) * PAGE_SIZE) })
  if (category) apiParams.set('category', category)
  if (query) apiParams.set('query', query)
  if (selectedPrice?.min !== undefined) apiParams.set('min_price', String(selectedPrice.min))
  if (selectedPrice?.max !== undefined) apiParams.set('max_price', String(selectedPrice.max))
  if (sort === 'price_asc' || sort === 'price_desc') apiParams.set('sort', sort)
  if (stockOnly) apiParams.set('in_stock', 'true')

  const hasFilters = Boolean(category || query || selectedPrice?.value || stockOnly || sort)
  const products = useResource<Product[]>(`/products?${apiParams}`)
  const items = products.result?.data ?? []
  const total = Number(products.result?.response.headers.get('X-Total-Count') ?? items.length)
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  function changeFilter(key: string, value: string) {
    const next = new URLSearchParams(params)
    next.delete('page')
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { preventScrollReset: true })
  }

  function clearFilters() {
    setParams(new URLSearchParams(), { preventScrollReset: true })
  }

  function goToPage(number: number) {
    const next = new URLSearchParams(params)
    if (number > 1) next.set('page', String(number))
    else next.delete('page')
    setParams(next)
    document.getElementById('san-pham')?.scrollIntoView()
  }

  return (
    <main id="noi-dung" className="store-container catalog-page">
      {!category && !query && page === 1 && (
        <section className="hero" aria-labelledby="hero-title">
          <img src="/media/hero.webp" alt="" fetchPriority="high" />
          <div className="hero-content">
            <h1 id="hero-title">Thiết bị công nghệ<br /><span>cho mỗi ngày.</span></h1>
            <p>Laptop, điện thoại và phụ kiện cho công việc, học tập và giải trí.</p>
            <a href="#san-pham" className="button hero-button">Xem sản phẩm</a>
          </div>
        </section>
      )}

      <section id="san-pham" className="catalog" aria-labelledby="catalog-title">
        <div className="catalog-heading">
          <div>
            {!category && !query && page === 1
              ? <h2 id="catalog-title">Sản phẩm</h2>
              : <h1 id="catalog-title">{query ? `Kết quả cho “${query}”` : category ? categoryInfo(category).label : 'Sản phẩm'}</h1>}
            {products.result && <p aria-live="polite">{total} sản phẩm</p>}
          </div>
          <div className="catalog-filters">
            <label className="stock-filter">
              <input type="checkbox" checked={stockOnly} onChange={(event) => changeFilter('stock', event.target.checked ? '1' : '')} />
              Còn hàng
            </label>
            <label className="sort-filter price-filter">
              <select aria-label="Lọc theo khoảng giá" value={selectedPrice?.value ?? ''} onChange={(event) => changeFilter('price', event.target.value)}>
                {PRICE_RANGES.map((range) => <option key={range.value} value={range.value}>{range.label}</option>)}
              </select>
              <ChevronDown aria-hidden="true" size={16} />
            </label>
            <label className="sort-filter">
              <SlidersHorizontal aria-hidden="true" size={16} />
              <select aria-label="Sắp xếp sản phẩm" value={sort} onChange={(event) => changeFilter('sort', event.target.value)}>
                <option value="">Mặc định</option>
                <option value="price_asc">Giá tăng dần</option>
                <option value="price_desc">Giá giảm dần</option>
              </select>
              <ChevronDown aria-hidden="true" size={16} />
            </label>
            {hasFilters && <button type="button" className="filter-reset" onClick={clearFilters}><RotateCcw size={15} aria-hidden="true" /> Xóa lọc</button>}
          </div>
        </div>

        {products.error ? <PageState title="Không tải được sản phẩm" message={products.error.message} retry={products.retry} />
          : products.pending ? <div className="product-grid" role="status" aria-label="Đang tải sản phẩm">{Array.from({ length: PAGE_SIZE }, (_, i) => <div className="skeleton" key={i} />)}</div>
          : items.length ? <div className="product-grid">{items.map((product) => <ProductCard key={product.product_id} product={product} />)}</div>
          : <PageState title="Không tìm thấy sản phẩm" message="Hãy thử từ khóa hoặc bộ lọc khác." />}

        {products.result && (pages > 1 || page > 1) && (
          <nav className="pagination" aria-label="Trang sản phẩm">
            <button className="button secondary" onClick={() => goToPage(page > pages ? pages : page - 1)} disabled={page <= 1}><ChevronLeft size={16} aria-hidden="true" /> Trang trước</button>
            <span>Trang {page} / {pages}</span>
            <button className="button secondary" onClick={() => goToPage(page + 1)} disabled={page >= pages}>Trang sau <ChevronRight size={16} aria-hidden="true" /></button>
          </nav>
        )}
      </section>
    </main>
  )
}

export function ProductPage({ addToCart }: { addToCart: (product: Product) => boolean }) {
  const { productId = '' } = useParams()
  const result = useResource<Product>(`/products/${encodeURIComponent(productId)}`)
  const product = result.result?.data
  const related = useResource<Product[]>(
    product ? `/products?${new URLSearchParams({ category: product.category, limit: '5' })}` : '',
  )
  const relatedItems = (related.result?.data ?? []).filter((item) => item.product_id !== product?.product_id).slice(0, 4)

  return (
    <main id="noi-dung" className="store-container inner-page">
      <nav className="breadcrumbs" aria-label="Đường dẫn">
        <Link to="/">Trang chủ</Link><ChevronRight size={14} aria-hidden="true" />
        <Link to={product ? `/?${new URLSearchParams({ category: product.category })}#san-pham` : '/#san-pham'}>{product ? categoryInfo(product.category).label : 'Sản phẩm'}</Link>
      </nav>
      {product ? <>
        <ProductDetails key={product.product_id} product={product} addToCart={addToCart} />
        {relatedItems.length > 0 && <section className="related-section" aria-labelledby="related-title">
          <h2 id="related-title">Sản phẩm tương tự</h2>
          <div className="product-grid">{relatedItems.map((item) => <ProductCard key={item.product_id} product={item} />)}</div>
        </section>}
      </>
        : result.error instanceof ApiError && result.error.status === 404 ? <PageState title="Sản phẩm không tồn tại" />
        : result.error ? <PageState title="Không tải được sản phẩm" message={result.error.message} retry={result.retry} />
        : <PageState title="Đang tải sản phẩm" />}
    </main>
  )
}

function ProductDetails({ product, addToCart }: { product: Product; addToCart: (product: Product) => boolean }) {
  const [feedback, setFeedback] = useState('')
  const stockLabel = product.stock_quantity > 5
    ? `Còn hàng (${product.stock_quantity} sản phẩm)`
    : product.stock_quantity > 0
      ? `Sắp hết hàng (chỉ còn ${product.stock_quantity})`
      : 'Hết hàng'
  return (
    <div className="product-detail">
      <div>
        <ProductImage product={product} />
        {product.image_url && <p className="image-note">Ảnh minh họa</p>}
      </div>
      <section className="product-summary">
        <span className="product-category">{categoryInfo(product.category).label}</span>
        <h1>{product.name}</h1>
        <strong className="detail-price">{formatPrice(product.price_vnd)}</strong>
        {product.description && <p className="summary-description">{product.description}</p>}
        <dl className="spec-list">
          <div><dt>Mã sản phẩm</dt><dd>{product.product_id}</dd></div>
          <div><dt>Tình trạng</dt><dd className={product.stock_quantity > 0 ? 'in-stock' : 'muted'}>{stockLabel}</dd></div>
          {product.warranty_months !== null && <div><dt>Bảo hành</dt><dd>{product.warranty_months} tháng chính hãng</dd></div>}
        </dl>
        <div className="product-buttons">
          <button className="button primary" disabled={product.stock_quantity < 1} onClick={() => setFeedback(addToCart(product) ? 'Đã thêm vào giỏ hàng.' : 'Giỏ hàng đã đạt số lượng hiện có.')}><ShoppingBag size={18} aria-hidden="true" /> Thêm vào giỏ</button>
          <Link className="button secondary" to="/gio-hang">Xem giỏ hàng</Link>
        </div>
        {feedback && <p className="form-message" role="status">{feedback}</p>}
      </section>
    </div>
  )
}
