const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }

  const body = await response.json()
  if (body && typeof body.code !== 'undefined' && body.code !== 1) {
    throw new Error(body.message || '接口调用失败')
  }
  return body
}

export function post(path, data = {}) {
  return apiRequest(path, {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function get(path) {
  return apiRequest(path, { method: 'GET' })
}
