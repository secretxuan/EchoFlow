/**
 * Preload 脚本
 * 暴露安全的 API 给渲染进程
 */
import { contextBridge, ipcRenderer } from 'electron'

// 暴露给渲染进程的 API
contextBridge.exposeInMainWorld('electronAPI', {
  // 状态
  getStatus: () => ipcRenderer.invoke('get-status'),
  
  // 设置
  getSettings: () => ipcRenderer.invoke('get-settings'),
  saveSettings: (settings: any) => ipcRenderer.invoke('save-settings', settings),
  resetApiUrl: () => ipcRenderer.invoke('reset-api-url'),
  
  // 认证 - API 登录/注册（通过主进程）
  apiLogin: (credentials: { email: string; password: string }) =>
    ipcRenderer.invoke('api-login', credentials),
  apiRegister: (data: { email: string; password: string; nickname?: string }) =>
    ipcRenderer.invoke('api-register', data),
  login: (tokens: { accessToken: string; refreshToken: string }) => 
    ipcRenderer.invoke('login', tokens),
  logout: () => ipcRenderer.invoke('logout'),
  
  // 通用 API 请求
  apiRequest: (options: { method: string; endpoint: string; body?: any }) =>
    ipcRenderer.invoke('api-request', options),
  
  // 控制
  toggleRecording: () => ipcRenderer.invoke('toggle-recording'),
  togglePrivacy: () => ipcRenderer.invoke('toggle-privacy'),
  
  // 数据
  getRecentCaptures: () => ipcRenderer.invoke('get-recent-captures'),
  
  // 平台信息
  platform: process.platform
})

// 暴露安全的 ipcRenderer 事件监听
contextBridge.exposeInMainWorld('electron', {
  ipcRenderer: {
    on: (channel: string, func: (...args: any[]) => void) => {
      const validChannels = ['update-available']
      if (validChannels.includes(channel)) {
        ipcRenderer.on(channel, func)
      }
    },
    removeListener: (channel: string, func: (...args: any[]) => void) => {
      const validChannels = ['update-available']
      if (validChannels.includes(channel)) {
        ipcRenderer.removeListener(channel, func)
      }
    }
  }
})

// 类型声明
declare global {
  interface Window {
    electronAPI: {
      getStatus: () => Promise<{
        isRecording: boolean
        privacyMode: boolean
        isLoggedIn: boolean
        accessToken?: string
      }>
      getSettings: () => Promise<any>
      saveSettings: (settings: any) => Promise<boolean>
      resetApiUrl: () => Promise<string>
      apiLogin: (credentials: { email: string; password: string }) => Promise<any>
      apiRegister: (data: { email: string; password: string; nickname?: string }) => Promise<any>
      login: (tokens: { accessToken: string; refreshToken: string }) => Promise<boolean>
      logout: () => Promise<boolean>
      apiRequest: (options: { method: string; endpoint: string; body?: any }) => Promise<any>
      toggleRecording: () => Promise<boolean>
      togglePrivacy: () => Promise<boolean>
      getRecentCaptures: () => Promise<any[]>
      platform: string
    }
    electron?: {
      ipcRenderer?: {
        on?: (channel: string, func: (...args: any[]) => void) => void
        removeListener?: (channel: string, func: (...args: any[]) => void) => void
      }
    }
  }
}
