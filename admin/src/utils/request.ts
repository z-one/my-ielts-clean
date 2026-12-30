import { ElMessage } from 'element-plus'
import { getToken, removeToken } from './auth'

export async function request<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const response = await fetch(`/api/admin${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers },
  })
  const data = await response.json()
  if (!response.ok || data.code !== 200) {
    const message = typeof data.detail === 'string' ? data.detail : data.msg || '请求失败，请检查输入后重试'
    if (response.status === 401 && path !== '/login') {
      removeToken()
      // Reload clears the mounted admin layout and all sensitive transient data.
      window.location.replace('/admin/#/login')
    }
    ElMessage.error(message)
    throw new Error(message)
  }
  return data
}

export const queryString = (query: Record<string, string | number>) => new URLSearchParams(
  Object.entries(query).map(([key, value]) => [key, String(value)]),
).toString()
