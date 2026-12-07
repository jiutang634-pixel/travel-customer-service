export const CUSTOMER_SERVICE_URL = import.meta.env.VITE_CUSTOMER_SERVICE_URL || 'http://127.0.0.1:8000'
export const BUSINESS_SERVICE_URL = import.meta.env.VITE_BUSINESS_SERVICE_URL || 'http://127.0.0.1:8001'
export const AI_SERVICE_URL = import.meta.env.VITE_AI_SERVICE_URL || 'http://127.0.0.1:8002'

const ORDER_TYPE_LABEL = {
  hotel_room: '酒店客房',
  scenic_ticket: '景区门票',
  flight_cabin: '机票',
  train_seat: '火车票',
  bus_seat: '汽车票',
  transfer_service: '接送机',
}

const ORDER_STATUS_LABEL = {
  pending_payment: '待支付',
  paid: '已支付',
  in_progress: '进行中',
  finished: '已完成',
  cancelled: '已取消',
  refunded: '已退款',
}

const REFUND_STATUS_LABEL = {
  pending: '待处理',
  approved: '审核通过',
  processing: '处理中',
  success: '退款成功',
  rejected: '已拒绝',
}

// 当前登录用户在旅游业务服务中的 ID（业务接口用 X-User-Id 鉴权）
let currentUserId = localStorage.getItem('customer_id') || '1'

async function parseResponse(response) {
  if (response.status === 204) return null
  const body = await response.json().catch(() => ({ detail: response.statusText }))
  if (!response.ok) {
    const detail = typeof body.detail === 'string' ? body.detail : body.detail?.message
    throw new Error(detail || body.message || response.statusText)
  }
  return body
}

function businessFetch(path, options = {}) {
  return fetch(`${BUSINESS_SERVICE_URL}${path}`, {
    ...options,
    headers: { 'X-User-Id': String(currentUserId), ...(options.headers || {}) },
  })
}

function wrap(data) {
  return { success: true, code: 'OK', message: '', data }
}

function mapOrder(order) {
  const items = (order.items || []).map((item) => ({
    product_id: item.orderItemId,
    product_name: item.productName,
    quantity: 1,
    unit_price: item.saleAmount,
    travel_time: item.travelTime,
    travel_end_time: item.travelEndTime,
  }))
  return {
    id: order.orderNo,
    order_id: order.orderId,
    status: order.statusCode,
    status_label: ORDER_STATUS_LABEL[order.statusCode] || order.statusCode,
    total_amount: Number(order.payableAmount ?? order.goodsAmount ?? 0),
    refunded_amount: Number(order.refundedAmount || 0),
    created_at: order.createdAt,
    items: items.length
      ? items
      : [{
          product_id: order.orderId,
          product_name: ORDER_TYPE_LABEL[order.orderTypeCode] || order.orderTypeCode,
          quantity: 1,
          unit_price: Number(order.payableAmount ?? 0),
        }],
  }
}

function mapRefund(record) {
  return {
    id: record.refundRequestNo || String(record.refundRequestId),
    kind: 'refund',
    status: record.statusCode,
    status_label: REFUND_STATUS_LABEL[record.statusCode] || record.statusCode,
    reason: `申请退款 ¥${Number(record.requestedAmount || 0).toFixed(2)}`,
    created_at: record.requestedAt,
  }
}

async function resolveOrderId(idOrNo) {
  if (/^\d+$/.test(String(idOrNo))) return String(idOrNo)
  const list = await parseResponse(await businessFetch('/api/v1/orders?pageSize=100'))
  const matched = (list.list || []).find((order) => order.orderNo === idOrNo)
  if (!matched) throw new Error(`没有找到订单 ${idOrNo}`)
  return String(matched.orderId)
}

export async function login(userId, role = 'user') {
  const result = await parseResponse(await fetch(`${CUSTOMER_SERVICE_URL}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_id: String(userId), role }),
  }))
  currentUserId = String(userId)
  return {
    access_token: result.access_token,
    display_name: result.nickname,
    principal: { user_id: result.user_id, role: result.role },
  }
}

export async function listDemoUsers() {
  return parseResponse(await fetch(`${BUSINESS_SERVICE_URL}/api/v1/demo/users`))
}

export async function apiFetch(baseUrl, path, token, options = {}) {
  const headers = { Authorization: `Bearer ${token}`, ...(options.headers || {}) }
  return parseResponse(await fetch(`${baseUrl}${path}`, { ...options, headers }))
}

export const customerApi = {
  history: (token) => apiFetch(CUSTOMER_SERVICE_URL, '/api/v1/chat/history', token),
  send: (token, payload) => apiFetch(CUSTOMER_SERVICE_URL, '/api/v1/chat/messages', token, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }),
}

export const commerceApi = {
  // 产品：按关键词搜索酒店与景区
  products: async () => {
    const result = await parseResponse(await businessFetch('/api/v1/products/search?pageSize=8'))
    return wrap((result.list || []).map((item) => ({
      id: `${item.productType}:${item.productId}`,
      name: item.name,
      category: `${item.productType === 'hotel' ? '酒店' : '景区'} · ${item.tag || ''} · ${item.areaFullName || ''}`,
      summary: item.summary,
      product_type: item.productType,
      product_id: item.productId,
    })))
  },
  orders: async () => {
    const result = await parseResponse(await businessFetch('/api/v1/orders?pageSize=50'))
    return wrap((result.list || []).map(mapOrder))
  },
  order: async (_token, idOrNo) => {
    const orderId = await resolveOrderId(idOrNo)
    const detail = await parseResponse(await businessFetch(`/api/v1/orders/${orderId}`))
    return wrap(mapOrder(detail))
  },
  refunds: async (_token, idOrNo = '') => {
    if (!idOrNo) {
      const result = await parseResponse(await businessFetch('/api/v1/refund-requests?pageSize=50'))
      return wrap((result.list || []).map(mapRefund))
    }
    const orderId = await resolveOrderId(idOrNo)
    const result = await parseResponse(await businessFetch(`/api/v1/orders/${orderId}/refund-records`))
    return wrap((result.list || []).map(mapRefund))
  },
  cancel: async (_token, idOrNo) => {
    const orderId = await resolveOrderId(idOrNo)
    await parseResponse(await businessFetch(`/api/v1/orders/${orderId}/cancel`, { method: 'POST' }))
    return wrap(null)
  },
  createRefund: async (_token, idOrNo, payload) => {
    const orderId = await resolveOrderId(idOrNo)
    const detail = await parseResponse(await businessFetch(`/api/v1/orders/${orderId}`))
    const item = (detail.items || []).find((entry) => ['paid', 'ticketed', 'completed'].includes(entry.statusCode))
    if (!item) throw new Error('该订单明细当前状态不支持申请退款')
    const refunded = Number(item.refundedAmount || 0)
    const remaining = Number(item.saleAmount) - refunded
    if (remaining <= 0) throw new Error('该订单明细已无可退金额')
    await parseResponse(await businessFetch(
      `/api/v1/orders/${orderId}/items/${item.orderItemId}/refund-requests`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          requestedAmount: Number(payload.requestedAmount ?? remaining),
          reason: payload.reason || '用户申请退款',
        }),
      },
    ))
    return wrap(null)
  },
}

export function createRealtimeConnection(token, callbacks = {}) {
  let socket
  let stopped = false
  let retryTimer
  let attempts = 0
  let hasConnected = false
  const websocketUrl = `${CUSTOMER_SERVICE_URL.replace(/^http/, 'ws')}/api/v1/realtime`

  const clearTimers = () => {
    window.clearTimeout(retryTimer)
  }
  const connect = () => {
    if (stopped) return
    callbacks.onState?.(attempts ? 'reconnecting' : 'connecting')
    socket = new WebSocket(websocketUrl)
    socket.addEventListener('open', () => socket.send(JSON.stringify({ type: 'authenticate', token })))
    socket.addEventListener('message', (browserEvent) => {
      const event = JSON.parse(browserEvent.data)
      if (event.event_type === 'connected') {
        const reconnected = hasConnected
        hasConnected = true
        attempts = 0
        callbacks.onState?.('connected')
        callbacks.onConnected?.({ reconnected })
      } else {
        callbacks.onEvent?.(event)
      }
    })
    socket.addEventListener('close', () => {
      clearTimers()
      if (stopped) return callbacks.onState?.('closed')
      callbacks.onState?.('reconnecting')
      retryTimer = window.setTimeout(connect, Math.min(1000 * (2 ** attempts++), 10000))
    })
    socket.addEventListener('error', () => socket?.close())
  }
  connect()
  return { close() { stopped = true; clearTimers(); socket?.close(1000, 'client closed') } }
}

export function newId(prefix) {
  return `${prefix}_${Date.now()}_${Math.random().toString(16).slice(2)}`
}
