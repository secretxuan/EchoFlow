import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Mail, Lock, Sparkles, ArrowRight } from 'lucide-react'
import { useAuthStore } from '@/stores/auth'
import { Button } from '@/components/Button'
import { Input } from '@/components/Input'
import { Card } from '@/components/Card'

export default function LoginPage() {
  const navigate = useNavigate()
  const { login, loginWithOtp, register } = useAuthStore()
  
  const [mode, setMode] = useState<'login' | 'register' | 'otp'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [nickname, setNickname] = useState('')
  const [otpCode, setOtpCode] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    
    try {
      if (mode === 'register') {
        await register(email, password, nickname)
        setMode('login')
        setError('')
      } else if (mode === 'otp') {
        await loginWithOtp(email, password, otpCode)
        navigate('/')
      } else {
        const result = await login(email, password)
        if (result.requiresOtp) {
          setMode('otp')
        } else {
          navigate('/')
        }
      }
    } catch (err: any) {
      setError(err.response?.data?.message || '操作失败，请重试')
    } finally {
      setLoading(false)
    }
  }
  
  return (
    <div className="min-h-screen bg-base flex items-center justify-center p-4">
      {/* 背景效果 */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-primary/20 rounded-full blur-3xl" />
        <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-purple-600/20 rounded-full blur-3xl" />
      </div>
      
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="w-full max-w-md relative z-10"
      >
        {/* Logo */}
        <div className="text-center mb-8">
          <motion.div
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ type: 'spring', duration: 0.5 }}
            className="inline-flex items-center justify-center w-16 h-16 rounded-3xl bg-gradient-to-br from-primary to-purple-600 mb-4 shadow-glow"
          >
            <Sparkles className="w-8 h-8 text-white" />
          </motion.div>
          <h1 className="text-3xl font-bold text-text-primary">EchoFlow</h1>
          <p className="text-text-secondary mt-2">智能记忆助手</p>
        </div>
        
        {/* 登录卡片 */}
        <Card glass className="p-8">
          <h2 className="text-xl font-semibold text-text-primary mb-6 text-center">
            {mode === 'login' && '欢迎回来'}
            {mode === 'register' && '创建账户'}
            {mode === 'otp' && '验证身份'}
          </h2>
          
          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'otp' ? (
              <>
                <p className="text-text-secondary text-sm text-center mb-4">
                  我们已向 {email} 发送了验证码
                </p>
                <Input
                  label="验证码"
                  placeholder="输入 6 位验证码"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  maxLength={6}
                />
              </>
            ) : (
              <>
                <Input
                  label="邮箱"
                  type="email"
                  placeholder="your@email.com"
                  icon={<Mail className="w-4 h-4" />}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
                
                <Input
                  label="密码"
                  type="password"
                  placeholder="••••••••"
                  icon={<Lock className="w-4 h-4" />}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={6}
                />
                
                {mode === 'register' && (
                  <Input
                    label="昵称（可选）"
                    placeholder="你的名字"
                    value={nickname}
                    onChange={(e) => setNickname(e.target.value)}
                  />
                )}
              </>
            )}
            
            {error && (
              <p className="text-danger text-sm text-center">{error}</p>
            )}
            
            <Button
              type="submit"
              className="w-full"
              loading={loading}
              icon={<ArrowRight className="w-4 h-4" />}
            >
              {mode === 'login' && '登录'}
              {mode === 'register' && '注册'}
              {mode === 'otp' && '验证'}
            </Button>
          </form>
          
          {mode !== 'otp' && (
            <div className="mt-6 text-center">
              <button
                type="button"
                onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
                className="text-sm text-text-secondary hover:text-primary transition-colors"
              >
                {mode === 'login' ? '没有账户？立即注册' : '已有账户？立即登录'}
              </button>
            </div>
          )}
        </Card>
      </motion.div>
    </div>
  )
}

