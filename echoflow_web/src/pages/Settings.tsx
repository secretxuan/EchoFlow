import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { 
  Settings as SettingsIcon, 
  Shield, 
  Save,
  Plus,
  X,
  Key,
  Trash2,
  LogOut
} from 'lucide-react'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { Input } from '@/components/Input'
import { api } from '@/lib/api'
import { useAuthStore } from '@/stores/auth'
import { toast } from '@/stores/toast'
import { useNavigate } from 'react-router-dom'

export default function SettingsPage() {
  const { user, setUser, logout } = useAuthStore()
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  
  // 用户设置
  const [nickname, setNickname] = useState(user?.nickname || '')
  const [timezone, setTimezone] = useState(user?.timezone || 'Asia/Shanghai')
  const [reportHour, setReportHour] = useState(20)
  
  // 隐私设置
  const [appBlacklist, setAppBlacklist] = useState<string[]>([])
  const [domainBlacklist, setDomainBlacklist] = useState<string[]>([])
  const [newApp, setNewApp] = useState('')
  const [newDomain, setNewDomain] = useState('')
  
  useEffect(() => {
    loadSettings()
  }, [])
  
  const loadSettings = async () => {
    setLoading(true)
    try {
      const response = await api.get('/users/me/settings')
      setReportHour(response.data.report_time_hour || 20)
      setTimezone(response.data.timezone || 'Asia/Shanghai')
      if (response.data.privacy) {
        setAppBlacklist(response.data.privacy.app_blacklist || [])
        setDomainBlacklist(response.data.privacy.domain_blacklist || [])
      }
    } catch (error) {
      console.error('Failed to load settings:', error)
      toast.error('加载设置失败')
    } finally {
      setLoading(false)
    }
  }
  
  const saveUserSettings = async () => {
    setSaving(true)
    try {
      const response = await api.put('/users/me', {
        nickname,
        timezone,
        report_time_hour: reportHour
      })
      setUser(response.data)
      toast.success('设置已保存')
    } catch (error) {
      console.error('Failed to save settings:', error)
      toast.error('保存失败')
    } finally {
      setSaving(false)
    }
  }
  
  const savePrivacySettings = async () => {
    setSaving(true)
    try {
      await api.put('/users/me/settings/privacy', {
        app_blacklist: appBlacklist,
        domain_blacklist: domainBlacklist,
        auto_blur_sensitive: true
      })
      toast.success('隐私设置已保存')
    } catch (error) {
      console.error('Failed to save privacy settings:', error)
      toast.error('保存失败')
    } finally {
      setSaving(false)
    }
  }
  
  const addToBlacklist = (type: 'app' | 'domain') => {
    if (type === 'app' && newApp.trim()) {
      setAppBlacklist((prev) => [...prev, newApp.trim()])
      setNewApp('')
    } else if (type === 'domain' && newDomain.trim()) {
      setDomainBlacklist((prev) => [...prev, newDomain.trim()])
      setNewDomain('')
    }
  }
  
  const removeFromBlacklist = (type: 'app' | 'domain', item: string) => {
    if (type === 'app') {
      setAppBlacklist((prev) => prev.filter((i) => i !== item))
    } else {
      setDomainBlacklist((prev) => prev.filter((i) => i !== item))
    }
  }
  
  const handleLogout = () => {
    logout()
    toast.success('已退出登录')
    navigate('/login')
  }
  
  const handleDeleteAccount = async () => {
    if (!confirm('确定要删除账户吗？此操作不可撤销，所有数据将被永久删除。')) return
    
    try {
      await api.delete('/users/me')
      logout()
      toast.success('账户已删除')
      navigate('/login')
    } catch (error) {
      toast.error('删除账户失败')
    }
  }
  
  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
      </div>
    )
  }
  
  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-text-primary">设置</h1>
        <p className="text-text-secondary">管理你的账户和偏好</p>
      </div>
      
      {/* 个人设置 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
      >
        <Card>
          <div className="flex items-center gap-3 mb-6">
            <div className="p-2 rounded-xl bg-primary/20">
              <SettingsIcon className="w-5 h-5 text-primary" />
            </div>
            <h2 className="text-lg font-semibold text-text-primary">个人设置</h2>
          </div>
          
          <div className="space-y-4">
            <Input
              label="昵称"
              value={nickname}
              onChange={(e) => setNickname(e.target.value)}
              placeholder="你的名字"
            />
            
            <div>
              <label className="block text-sm text-text-secondary mb-1">时区</label>
              <select
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="w-full px-4 py-2.5 rounded-xl bg-surface border border-white/10 text-text-primary"
              >
                <option value="Asia/Shanghai">中国标准时间 (UTC+8)</option>
                <option value="America/New_York">美国东部时间</option>
                <option value="Europe/London">伦敦时间</option>
                <option value="Asia/Tokyo">东京时间</option>
              </select>
            </div>
            
            <div>
              <label className="block text-sm text-text-secondary mb-1">
                日报生成时间
              </label>
              <select
                value={reportHour}
                onChange={(e) => setReportHour(parseInt(e.target.value))}
                className="w-full px-4 py-2.5 rounded-xl bg-surface border border-white/10 text-text-primary"
              >
                {Array.from({ length: 24 }, (_, i) => (
                  <option key={i} value={i}>
                    {i.toString().padStart(2, '0')}:00
                  </option>
                ))}
              </select>
            </div>
            
            <Button
              onClick={saveUserSettings}
              loading={saving}
              icon={<Save className="w-4 h-4" />}
            >
              保存设置
            </Button>
          </div>
        </Card>
      </motion.div>
      
      {/* 隐私设置 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
      >
        <Card>
          <div className="flex items-center gap-3 mb-6">
            <div className="p-2 rounded-xl bg-danger/20">
              <Shield className="w-5 h-5 text-danger" />
            </div>
            <h2 className="text-lg font-semibold text-text-primary">隐私光环</h2>
          </div>
          
          <div className="space-y-6">
            {/* 应用黑名单 */}
            <div>
              <label className="block text-sm text-text-secondary mb-2">
                应用黑名单（以下应用激活时暂停录制）
              </label>
              <div className="flex gap-2 mb-2">
                <Input
                  value={newApp}
                  onChange={(e) => setNewApp(e.target.value)}
                  placeholder="输入应用名，如 1Password"
                  className="flex-1"
                />
                <Button
                  variant="secondary"
                  icon={<Plus className="w-4 h-4" />}
                  onClick={() => addToBlacklist('app')}
                >
                  添加
                </Button>
              </div>
              <div className="flex flex-wrap gap-2">
                {appBlacklist.map((app) => (
                  <span
                    key={app}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-white/5 text-sm text-text-secondary"
                  >
                    {app}
                    <button
                      onClick={() => removeFromBlacklist('app', app)}
                      className="hover:text-danger"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
            </div>
            
            {/* 域名黑名单 */}
            <div>
              <label className="block text-sm text-text-secondary mb-2">
                网站黑名单（浏览以下域名时暂停录制）
              </label>
              <div className="flex gap-2 mb-2">
                <Input
                  value={newDomain}
                  onChange={(e) => setNewDomain(e.target.value)}
                  placeholder="输入域名，如 *.bank.com"
                  className="flex-1"
                />
                <Button
                  variant="secondary"
                  icon={<Plus className="w-4 h-4" />}
                  onClick={() => addToBlacklist('domain')}
                >
                  添加
                </Button>
              </div>
              <div className="flex flex-wrap gap-2">
                {domainBlacklist.map((domain) => (
                  <span
                    key={domain}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-white/5 text-sm text-text-secondary"
                  >
                    {domain}
                    <button
                      onClick={() => removeFromBlacklist('domain', domain)}
                      className="hover:text-danger"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
            </div>
            
            <Button
              onClick={savePrivacySettings}
              loading={saving}
              icon={<Save className="w-4 h-4" />}
            >
              保存隐私设置
            </Button>
          </div>
        </Card>
      </motion.div>
      
      {/* 账户操作 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
      >
        <Card>
          <div className="flex items-center gap-3 mb-6">
            <div className="p-2 rounded-xl bg-warning/20">
              <Key className="w-5 h-5 text-warning" />
            </div>
            <h2 className="text-lg font-semibold text-text-primary">账户操作</h2>
          </div>
          
          <div className="space-y-4">
            <div className="flex items-center justify-between p-4 rounded-xl bg-white/5">
              <div>
                <p className="font-medium text-text-primary">退出登录</p>
                <p className="text-sm text-text-secondary">退出当前账户</p>
              </div>
              <Button
                variant="secondary"
                icon={<LogOut className="w-4 h-4" />}
                onClick={handleLogout}
              >
                退出
              </Button>
            </div>
            
            <div className="flex items-center justify-between p-4 rounded-xl bg-danger/5 border border-danger/20">
              <div>
                <p className="font-medium text-danger">删除账户</p>
                <p className="text-sm text-text-secondary">永久删除账户和所有数据</p>
              </div>
              <Button
                variant="danger"
                icon={<Trash2 className="w-4 h-4" />}
                onClick={handleDeleteAccount}
              >
                删除
              </Button>
            </div>
          </div>
        </Card>
      </motion.div>
    </div>
  )
}

