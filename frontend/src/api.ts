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
  status: string
  order_date: string
  estimated_delivery: string | null
  delivered_date: string | null
  carrier: string | null
  tracking_number: string | null
  delivery_address: string | null
  items: OrderItem[]
  total_vnd: number
}

export interface OrderPreview {
  action_id: string
  confirmation_token: string
  change: { items: OrderItem[]; total_vnd: number; delivery_address: string; payment: string }
}

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message)
  }
}

type Options = { token?: string; body?: object; signal?: AbortSignal }
type ApiResult<T> = { data: T; response: Response }

export async function request<T>(path: string, { token, body, signal }: Options = {}): Promise<ApiResult<T>> {
  const headers = new Headers({ Accept: 'application/json' })
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (body) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, {
      headers,
      method: body ? 'POST' : 'GET',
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

type Resource<T> = { result?: ApiResult<T>; error?: Error; pending: boolean; retry: () => void }

export function useResource<T>(path: string, token?: string): Resource<T> {
  const [attempt, setAttempt] = useState(0)
  const key = `${path}\n${token ?? ''}\n${attempt}`
  const [state, setState] = useState<{ key: string; result?: ApiResult<T>; error?: Error }>()

  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    request<T>(path, { token, signal: controller.signal }).then(
      (result) => { if (!controller.signal.aborted) setState({ key, result }) },
      (error: Error) => { if (!controller.signal.aborted) setState({ key, error }) },
    )
    return () => controller.abort()
  }, [key, path, token])

  const current = state?.key === key ? state : undefined
  return { result: current?.result, error: current?.error, pending: Boolean(path && !current), retry: () => setAttempt((value) => value + 1) }
}
