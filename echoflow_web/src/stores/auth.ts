import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { api } from '@/lib/api'

interface User {
  id: string
  email: string
  nickname: string | null
  avatar_url: string | null
  subscription_tier: string
  timezone: string
}

interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  
  // Actions
  login: (email: string, password: string) => Promise<{ requiresOtp: boolean }>
  loginWithOtp: (email: string, password: string, otpCode: string) => Promise<void>
  register: (email: string, password: string, nickname?: string) => Promise<void>
  logout: () => void
  refreshAccessToken: () => Promise<void>
  setUser: (user: User) => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      
      login: async (email, password) => {
        const response = await api.post('/auth/login', { email, password })
        
        if (response.data.requires_otp) {
          return { requiresOtp: true }
        }
        
        const { user, tokens } = response.data
        set({
          user,
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
          isAuthenticated: true,
        })
        
        return { requiresOtp: false }
      },
      
      loginWithOtp: async (email, password, otpCode) => {
        const response = await api.post('/auth/login/verify', {
          email,
          password,
          otp_code: otpCode,
        })
        
        const { user, tokens } = response.data
        set({
          user,
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
          isAuthenticated: true,
        })
      },
      
      register: async (email, password, nickname) => {
        await api.post('/auth/register', { email, password, nickname })
      },
      
      logout: () => {
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          isAuthenticated: false,
        })
      },
      
      refreshAccessToken: async () => {
        const { refreshToken } = get()
        if (!refreshToken) {
          throw new Error('No refresh token')
        }
        
        const response = await api.post('/auth/refresh', {
          refresh_token: refreshToken,
        })
        
        set({
          accessToken: response.data.access_token,
          refreshToken: response.data.refresh_token,
        })
      },
      
      setUser: (user) => set({ user }),
    }),
    {
      name: 'echoflow-auth',
      partialize: (state) => ({
        user: state.user,
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
)

