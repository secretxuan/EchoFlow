/**
 * 共享类型定义
 */

// 存储类型
export interface StoreSchema {
  apiBaseUrl: string
  accessToken: string
  refreshToken: string
  captureInterval: number
  isRecording: boolean
  privacyMode: boolean
  appBlacklist: string[]
  domainBlacklist: string[]
}

