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
