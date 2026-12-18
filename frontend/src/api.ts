import { useEffect, useState } from 'react'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

export interface Product {
  product_id: string
  name: string
  category: string
  price_vnd: number
  stock_quantity: number
  description: string | null
  warranty_months: number | null
  image_url: string | null
}

export interface UserProfile {
  user_id: string
  name: string
  email: string
}

export interface UserSummary extends UserProfile {
  total_orders: number
  active_orders_count: number
  active_orders: string[]
  total_tickets: number
  open_tickets_count: number
  open_tickets: string[]
}

export interface SupportTicket {
  ticket_id: string
  user_id: string
  user_name: string | null
  issue: string
  priority: string | null
  status: string
  assigned_to: string | null
  created: string | null
  created_at: string | null
  last_update: string | null
  resolution: string | null
}

export interface Transaction {
  transaction_id: string
  user_id: string
  amount_vnd: number
  payment_method: string
  status: string
  timestamp: string
  linked_order: string | null
  note: string | null
}

export interface Session {
  access_token: string
  user_id: string
  role: 'user' | 'admin'
}

export interface OrderItem {
  name: string
  quantity: number
  price_vnd: number
}

export interface Order {
  order_id: string
  customer: string
  status: string
  payment: string
  order_date: string
  estimated_delivery: string | null
  delivered_date: string | null
  carrier: string | null
  tracking_number: string | null
  delivery_address: string | null
  contact_phone: string | null
  shipping_method?: string
  shipping_fee_vnd?: number
  subtotal_vnd?: number
  note?: string | null
  return_reason?: string | null
  return_status?: string | null
  refund_method?: string | null
  estimated_refund_date?: string | null
  cancellation_reason?: string | null
  refund_status?: string | null
  items: OrderItem[]
  total_vnd: number
}

type ExistingOrderChange = { order_id: string; current_status: string }

export interface CheckoutChange {
  action: 'create'
  items: OrderItem[]
  subtotal_vnd?: number
  shipping_method?: string
  shipping_fee_vnd?: number
  total_vnd: number
  delivery_address: string | null
  contact_phone: string
  payment: string
  note?: string | null
}

export type OrderChange = CheckoutChange | (ExistingOrderChange & (
  { action: 'cancel'; reason: string | null }
  | { action: 'update_address'; current_address: string | null; new_address: string }
  | { action: 'return'; reason: string; refund_method: string | null }
))

export interface OrderPreview<Change extends OrderChange = OrderChange> {
  action_id: string
  confirmation_token: string
  expires_at: number
  change: Change
}

export interface ChatResponse {
  reply: string
  order_previews: OrderPreview[]
}

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message)
  }
}

type Options = {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  token?: string
  body?: object
  signal?: AbortSignal
}
type ApiResult<T> = { data: T; response: Response }

export async function request<T>(path: string, { method, token, body, signal }: Options = {}): Promise<ApiResult<T>> {
  const headers = new Headers({ Accept: 'application/json' })
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (body) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, {
      headers,
      method: method ?? (body ? 'POST' : 'GET'),
      body: body ? JSON.stringify(body) : undefined,
      signal,
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'Không kết nối được với máy chủ. Vui lòng thử lại.')
  }

  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const message = typeof payload?.detail === 'string' ? payload.detail : 'Không thể hoàn tất yêu cầu.'
    throw new ApiError(response.status, message)
  }

  return { data: response.status === 204 ? undefined as T : await response.json(), response }
}

export function confirmOrderPreview(preview: OrderPreview, token: string, signal: AbortSignal) {
  return request<Order>(`/order-actions/${encodeURIComponent(preview.action_id)}/confirm`, {
    token, signal, body: { confirmation_token: preview.confirmation_token },
  })
}

export type Resource<T> = { result?: ApiResult<T>; error?: Error; pending: boolean; retry: () => void }

export function useResource<T>(path: string, token?: string, refreshMs?: number): Resource<T> {
  const [attempt, setAttempt] = useState(0)
  const key = `${path}\n${token ?? ''}\n${attempt}`
  const [state, setState] = useState<{ key: string; result?: ApiResult<T>; error?: Error }>()

  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    async function load() {
      try {
        const result = await request<T>(path, { token, signal: controller.signal })
        if (!controller.signal.aborted) setState({ key, result })
      } catch (error) {
        if (!controller.signal.aborted && error instanceof Error) setState({ key, error })
      } finally {
        if (refreshMs && !controller.signal.aborted) timer = setTimeout(load, refreshMs)
      }
    }
    void load()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [key, path, token, refreshMs])

  const current = state?.key === key ? state : undefined
  return { result: current?.result, error: current?.error, pending: Boolean(path && !current), retry: () => setAttempt((value) => value + 1) }
}
