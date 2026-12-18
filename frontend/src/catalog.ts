import { Headphones, Laptop, LayoutGrid, Mouse, Package, Smartphone, Tablet, Watch } from 'lucide-react'

const categories = new Map([
  ['Laptops', { label: 'Laptop', icon: Laptop }],
  ['Mobile Phones', { label: 'Điện thoại', icon: Smartphone }],
  ['Tablets', { label: 'Máy tính bảng', icon: Tablet }],
  ['Audio', { label: 'Âm thanh', icon: Headphones }],
  ['Wearables', { label: 'Thiết bị đeo', icon: Watch }],
  ['Computer Accessories', { label: 'Phụ kiện', icon: Mouse }],
])

export function categoryInfo(category: string) {
  if (!category) return { label: 'Tất cả sản phẩm', icon: LayoutGrid }
  return categories.get(category) ?? { label: category, icon: Package }
}

export function sortCategories(values: string[]) {
  const known = [...categories.keys()].filter((category) => values.includes(category))
  return [...known, ...values.filter((category) => !categories.has(category))]
}

const priceFormat = new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND', maximumFractionDigits: 0 })
const dateFormat = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'medium', timeZone: 'UTC' })

export const formatPrice = (amount: number) => priceFormat.format(amount)

export function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : dateFormat.format(date)
}

export const awaitingConfirmation = 'Awaiting Confirmation'

const orderStatuses = new Map([
  [awaitingConfirmation, 'Chờ xác nhận'],
  ['Pending Payment', 'Chờ thanh toán'], ['Processing', 'Đang xử lý'], ['Shipped', 'Đã gửi hàng'],
  ['In Transit', 'Đang vận chuyển'], ['Delivered', 'Đã giao'], ['Cancelled', 'Đã hủy'],
  ['Delayed', 'Giao hàng chậm'], ['Return Requested', 'Đã yêu cầu trả hàng'],
  ['Partially Refunded', 'Đã hoàn tiền một phần'], ['Refunded', 'Đã hoàn tiền'],
])

export const formatOrderStatus = (status: string) => orderStatuses.get(status) ?? status

export type ShippingMethod = 'Standard' | 'Express' | 'Same-Day'

export const FREE_SHIPPING_THRESHOLD_VND = 500_000

export const SHIPPING_OPTIONS: {
  value: ShippingMethod
  label: string
  eta: string
  feeVnd: number
}[] = [
  { value: 'Standard', label: 'Giao tiêu chuẩn', eta: '3–5 ngày làm việc (Miễn phí đơn ≥ 500.000 ₫)', feeVnd: 30_000 },
  { value: 'Express', label: 'Giao nhanh', eta: '1–2 ngày làm việc', feeVnd: 60_000 },
  { value: 'Same-Day', label: 'Giao trong ngày (Hà Nội / TP.HCM)', eta: 'Trong ngày (đặt trước 12:00)', feeVnd: 90_000 },
]

export function calculateShippingFee(subtotalVnd: number, method: ShippingMethod): number {
  if (method === 'Standard' && subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND) return 0
  return SHIPPING_OPTIONS.find((item) => item.value === method)?.feeVnd ?? 30_000
}

export function formatShippingMethod(method?: string): string {
  return SHIPPING_OPTIONS.find((item) => item.value === method)?.label ?? method ?? 'Giao tiêu chuẩn'
}

export const PAYMENT_METHODS: { value: string; label: string; note: string }[] = [
  { value: 'Cash on Delivery (COD)', label: 'Thanh toán khi nhận hàng (COD)', note: 'Trả tiền mặt khi nhận hàng' },
  { value: 'VNPay QR', label: 'VNPay QR', note: 'Quét mã QR ngân hàng (mô phỏng)' },
  { value: 'MoMo e-wallet', label: 'Ví MoMo', note: 'Thanh toán ví điện tử MoMo (mô phỏng)' },
  { value: 'ZaloPay e-wallet', label: 'Ví ZaloPay', note: 'Thanh toán ví điện tử ZaloPay (mô phỏng)' },
  { value: 'Credit/Debit Card', label: 'Thẻ tín dụng / ghi nợ', note: 'Visa, Mastercard, JCB (mô phỏng)' },
  { value: 'Internet Banking', label: 'Chuyển khoản ngân hàng', note: 'Ngân hàng nội địa Việt Nam (mô phỏng)' },
]

export function formatPaymentMethod(payment: string): string {
  return PAYMENT_METHODS.find((item) => item.value === payment)?.label ?? payment
}

export const PRICE_RANGES: { value: string; label: string; min?: number; max?: number }[] = [
  { value: '', label: 'Tất cả mức giá' },
  { value: '0-3000000', label: 'Dưới 3 triệu', min: 0, max: 3_000_000 },
  { value: '3000000-10000000', label: '3 – 10 triệu', min: 3_000_000, max: 10_000_000 },
  { value: '10000000-20000000', label: '10 – 20 triệu', min: 10_000_000, max: 20_000_000 },
  { value: '20000000-', label: 'Trên 20 triệu', min: 20_000_000 },
]

export const RETURN_REASONS: { code: string; label: string }[] = [
  { code: 'R01', label: 'R01 – Sản phẩm bị lỗi khi nhận hàng' },
  { code: 'R02', label: 'R02 – Không đúng mô tả trên website' },
  { code: 'R03', label: 'R03 – Giao sai sản phẩm' },
  { code: 'R04', label: 'R04 – Hư hỏng trong quá trình vận chuyển' },
  { code: 'R05', label: 'R05 – Đổi ý (chỉ áp dụng sản phẩm còn nguyên seal, phí 50.000 ₫)' },
]

export const REFUND_METHODS: { value: string; label: string }[] = [
  { value: 'Original payment method', label: 'Hoàn về phương thức thanh toán ban đầu' },
  { value: 'VNPay', label: 'Tài khoản VNPay' },
  { value: 'MoMo', label: 'Ví MoMo' },
  { value: 'Bank Transfer', label: 'Chuyển khoản ngân hàng' },
]

const ticketStatuses = new Map([
  ['open', 'Đang mở'],
  ['In Progress', 'Đang xử lý'],
  ['Resolved', 'Đã giải quyết'],
  ['Closed', 'Đã đóng'],
])

export const formatTicketStatus = (status: string) => ticketStatuses.get(status) ?? status
