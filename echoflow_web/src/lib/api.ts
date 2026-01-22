import axios from 'axios'

const API_BASE_URL = '/api/v1'

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器 - 添加认证头
api.interceptors.request.use((config) => {
  const authData = localStorage.getItem('echoflow-auth')
  if (authData) {
    try {
      const { state } = JSON.parse(authData)
      if (state.accessToken) {
        config.headers.Authorization = `Bearer ${state.accessToken}`
      }
    } catch {
      // 忽略解析错误
    }
  }
  return config
})

// 响应拦截器 - 处理 401 错误
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    
    // 如果是 401 且不是刷新令牌请求
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true
      
      try {
        const authData = localStorage.getItem('echoflow-auth')
        if (authData) {
          const { state } = JSON.parse(authData)
          if (state.refreshToken) {
            const response = await api.post('/auth/refresh', {
              refresh_token: state.refreshToken,
            })
            
            // 更新存储
            const newState = {
              ...state,
              accessToken: response.data.access_token,
              refreshToken: response.data.refresh_token,
            }
            localStorage.setItem('echoflow-auth', JSON.stringify({ state: newState }))
            
            // 重试原始请求
            originalRequest.headers.Authorization = `Bearer ${response.data.access_token}`
            return api(originalRequest)
          }
        }
      } catch {
        // 刷新失败，清除认证状态
        localStorage.removeItem('echoflow-auth')
        window.location.href = '/login'
      }
    }
    
    return Promise.reject(error)
  }
)

