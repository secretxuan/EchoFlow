import axios from 'axios'

const API_BASE_URL = '/api/v1'

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 标记是否正在刷新
let isRefreshing = false
let failedQueue: Array<{
  resolve: (token: string) => void
  reject: (error: unknown) => void
}> = []

const processQueue = (error: unknown, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error)
    } else {
      prom.resolve(token!)
    }
  })
  failedQueue = []
}

// 跳转到登录页
const redirectToLogin = () => {
  localStorage.removeItem('echoflow-auth')
  // 避免重复跳转
  if (window.location.pathname !== '/login') {
    window.location.href = '/login'
  }
}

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
    
    // 如果是刷新请求本身失败，直接跳转登录
    if (originalRequest.url?.includes('/auth/refresh')) {
      redirectToLogin()
      return Promise.reject(error)
    }
    
    // 如果是 401 且不是重试请求
    if (error.response?.status === 401 && !originalRequest._retry) {
      // 如果正在刷新，等待刷新完成
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject })
        }).then((token) => {
          originalRequest.headers.Authorization = `Bearer ${token}`
          return api(originalRequest)
        }).catch((err) => {
          return Promise.reject(err)
        })
      }
      
      originalRequest._retry = true
      isRefreshing = true
      
      try {
        const authData = localStorage.getItem('echoflow-auth')
        if (!authData) {
          redirectToLogin()
          return Promise.reject(error)
        }
        
        const { state } = JSON.parse(authData)
        if (!state.refreshToken) {
          redirectToLogin()
          return Promise.reject(error)
        }
        
        const response = await axios.post(`${API_BASE_URL}/auth/refresh`, {
          refresh_token: state.refreshToken,
        })
        
        // 更新存储
        const newState = {
          ...state,
          accessToken: response.data.access_token,
          refreshToken: response.data.refresh_token,
        }
        localStorage.setItem('echoflow-auth', JSON.stringify({ state: newState }))
        
        // 处理等待队列
        processQueue(null, response.data.access_token)
        
        // 重试原始请求
        originalRequest.headers.Authorization = `Bearer ${response.data.access_token}`
        return api(originalRequest)
      } catch (refreshError) {
        processQueue(refreshError, null)
        redirectToLogin()
        return Promise.reject(refreshError)
      } finally {
        isRefreshing = false
      }
    }
    
    return Promise.reject(error)
  }
)

