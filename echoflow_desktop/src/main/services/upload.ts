/**
 * 上传服务
 * 负责将截图和元数据上传到后端服务器
 */
import axios, { AxiosInstance } from 'axios'
import FormData from 'form-data'
import Store from 'electron-store'
import { StoreSchema } from './types'

interface FrameData {
  imageData: Buffer
  timestamp: Date
  pHash: string
  appName?: string
  windowTitle?: string
  ocrText?: string
  isSensitive?: boolean
}

export class UploadService {
  private store: Store<StoreSchema>
  private client: AxiosInstance

  constructor(store: Store<StoreSchema>) {
    this.store = store
    
    // 创建 axios 实例
    this.client = axios.create({
      timeout: 30000,
    })

    // 请求拦截器 - 添加认证头
    this.client.interceptors.request.use((config) => {
      const token = this.store.get('accessToken') as string
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
      return config
    })

    // 响应拦截器 - 处理 token 刷新
    this.client.interceptors.response.use(
      (response) => response,
      async (error) => {
        if (error.response?.status === 401) {
          // 尝试刷新 token
          const refreshed = await this.refreshToken()
          if (refreshed) {
            // 重试原始请求
            const config = error.config
            config.headers.Authorization = `Bearer ${this.store.get('accessToken')}`
            return this.client(config)
          }
        }
        return Promise.reject(error)
      }
    )
  }

  /**
   * 刷新访问令牌
   */
  private async refreshToken(): Promise<boolean> {
    try {
      const refreshToken = this.store.get('refreshToken') as string
      if (!refreshToken) {
        return false
      }

      const baseUrl = this.store.get('apiBaseUrl') as string
      const response = await axios.post(`${baseUrl}/auth/refresh`, {
        refresh_token: refreshToken
      })

      this.store.set('accessToken', response.data.access_token)
      this.store.set('refreshToken', response.data.refresh_token)
      
      return true
    } catch {
      return false
    }
  }

  /**
   * 上传帧到服务器
   */
  async uploadFrame(data: FrameData): Promise<boolean> {
    const token = this.store.get('accessToken') as string
    if (!token) {
      console.log('[Upload] Not logged in, skipping upload')
      return false
    }

    try {
      const baseUrl = this.store.get('apiBaseUrl') as string
      
      // 创建 FormData
      const form = new FormData()
      form.append('image', data.imageData, {
        filename: 'screenshot.webp',
        contentType: 'image/webp'
      })
      form.append('timestamp', data.timestamp.toISOString())
      
      if (data.pHash) {
        form.append('p_hash', data.pHash)
      }
      if (data.appName) {
        form.append('app_name', data.appName)
      }
      if (data.windowTitle) {
        form.append('window_title', data.windowTitle)
      }
      if (data.ocrText) {
        form.append('ocr_text', data.ocrText)
      }
      if (data.isSensitive) {
        form.append('is_sensitive', 'true')
      }

      // 上传
      await this.client.post(`${baseUrl}/capture/upload`, form, {
        headers: {
          ...form.getHeaders(),
        }
      })

      return true
    } catch (error: any) {
      console.error('[Upload] Failed to upload frame:', error.message)
      return false
    }
  }
}

