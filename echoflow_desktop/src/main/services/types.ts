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
  // 用户可配置的 LLM 设置
  llmApiKey: string
  llmBaseUrl: string
  llmModel: string
  visionModel: string
}

