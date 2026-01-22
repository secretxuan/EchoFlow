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
  
  // 认证 - API 登录（通过主进程）
  apiLogin: (credentials: { email: string; password: string }) =>
    ipcRenderer.invoke('api-login', credentials),
  login: (tokens: { accessToken: string; refreshToken: string }) => 
    ipcRenderer.invoke('login', tokens),
  logout: () => ipcRenderer.invoke('logout'),
  
  // 控制
  toggleRecording: () => ipcRenderer.invoke('toggle-recording'),
  togglePrivacy: () => ipcRenderer.invoke('toggle-privacy'),
  
  // 数据
  getRecentCaptures: () => ipcRenderer.invoke('get-recent-captures'),
  
  // 平台信息
  platform: process.platform
})

// 类型声明
declare global {
  interface Window {
    electronAPI: {
      getStatus: () => Promise<{
        isRecording: boolean
        privacyMode: boolean
        isLoggedIn: boolean
      }>
      getSettings: () => Promise<any>
      saveSettings: (settings: any) => Promise<boolean>
      resetApiUrl: () => Promise<string>
      apiLogin: (credentials: { email: string; password: string }) => Promise<any>
      login: (tokens: { accessToken: string; refreshToken: string }) => Promise<boolean>
      logout: () => Promise<boolean>
      toggleRecording: () => Promise<boolean>
      togglePrivacy: () => Promise<boolean>
      getRecentCaptures: () => Promise<any[]>
      platform: string
    }
  }
}

