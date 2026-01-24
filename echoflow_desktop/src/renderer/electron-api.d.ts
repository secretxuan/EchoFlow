export {}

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
  }
}
