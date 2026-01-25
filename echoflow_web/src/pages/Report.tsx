import { useState, useEffect, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { 
  FileText, 
  Share2, 
  Download, 
  Trash2,
  Calendar,
  Copy,
  RefreshCw,
  Loader2
} from 'lucide-react'
import { motion } from 'framer-motion'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { api } from '@/lib/api'
import { formatDate } from '@/lib/utils'
import { toast } from '@/stores/toast'
import ReactMarkdown from 'react-markdown'

// 生成阶段的中文描述
const STAGE_LABELS: Record<string, string> = {
  loading: '加载数据',
  analyzing: '分析时段',
  summarizing: '汇总摘要',
  finalizing: '生成报告'
}

export default function ReportPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [reports, setReports] = useState<any[]>([])
  const [selectedReport, setSelectedReport] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  
  // 重新生成相关状态
  const [regenerating, setRegenerating] = useState(false)
  const [regeneratingStage, setRegeneratingStage] = useState<string>('')
  const [regeneratingMessage, setRegeneratingMessage] = useState<string>('')
  const [regeneratingProgress, setRegeneratingProgress] = useState<number>(0)
  
  useEffect(() => {
    loadReports()
  }, [])
  
  useEffect(() => {
    if (id && reports.length > 0) {
      const report = reports.find((r) => r.id === id)
      if (report) {
        setSelectedReport(report)
      } else {
        loadReport(id)
      }
    } else if (reports.length > 0 && !id) {
      setSelectedReport(reports[0])
    }
  }, [id, reports])
  
  const loadReports = async () => {
    try {
      const response = await api.get('/reports', { params: { limit: 30 } })
      setReports(response.data.items)
    } catch (error) {
      console.error('Failed to load reports:', error)
    } finally {
      setLoading(false)
    }
  }
  
  const loadReport = async (reportId: string) => {
    try {
      const response = await api.get(`/reports/${reportId}`)
      setSelectedReport(response.data)
    } catch (error) {
      console.error('Failed to load report:', error)
    }
  }
  
  const handleShare = async () => {
    if (!selectedReport) return
    try {
      const response = await api.post(`/reports/${selectedReport.id}/share`)
      const shareUrl = `${window.location.origin}/reports/shared/${response.data.share_token}`
      navigator.clipboard.writeText(shareUrl)
      toast.success('分享链接已复制到剪贴板')
    } catch (error) {
      console.error('Failed to share report:', error)
      toast.error('分享失败')
    }
  }
  
  const handleDelete = async () => {
    if (!selectedReport || !confirm('确定要删除这份日报吗？')) return
    try {
      await api.delete(`/reports/${selectedReport.id}`)
      setReports((prev) => prev.filter((r) => r.id !== selectedReport.id))
      setSelectedReport(null)
      toast.success('日报已删除')
      navigate('/reports')
    } catch (error) {
      console.error('Failed to delete report:', error)
      toast.error('删除失败')
    }
  }
  
  // 重新生成日报
  const handleRegenerate = useCallback(async () => {
    if (!selectedReport) return
    
    setRegenerating(true)
    setRegeneratingStage('')
    setRegeneratingMessage('')
    setRegeneratingProgress(0)
    
    try {
      // 🔥 修复: 从正确的存储位置读取token
      const authData = localStorage.getItem('echoflow-auth')
      let token = null
      if (authData) {
        try {
          const { state } = JSON.parse(authData)
          token = state.accessToken
        } catch {
          console.error('Failed to parse auth data')
        }
      }
      
      const response = await fetch('/api/v1/reports/generate/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'text/event-stream',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ 
          date: selectedReport.report_date,
          regenerate: true 
        })
      })
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      
      const reader = response.body?.getReader()
      if (!reader) {
        throw new Error('无法读取响应流')
      }
      
      const decoder = new TextDecoder()
      let buffer = ''
      
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))
              
              switch (data.type) {
                case 'stage':
                  setRegeneratingStage(data.stage)
                  setRegeneratingMessage(data.message)
                  setRegeneratingProgress(data.progress || 0)
                  break
                  
                case 'report':
                  // 报告内容已生成
                  break
                  
                case 'done':
                  // 生成完成，重新加载日报
                  if (data.report_id) {
                    await loadReport(data.report_id)
                  }
                  await loadReports()
                  toast.success('日报重新生成成功')
                  break
                  
                case 'error':
                  toast.error(data.message || '重新生成失败')
                  break
              }
            } catch (e) {
              console.error('Failed to parse SSE data:', e)
            }
          }
        }
      }
    } catch (error) {
      console.error('Failed to regenerate report:', error)
      toast.error(error instanceof Error ? error.message : '重新生成失败')
    } finally {
      setRegenerating(false)
      setRegeneratingStage('')
      setRegeneratingMessage('')
      setRegeneratingProgress(0)
    }
  }, [selectedReport])
  
  const handleCopyContent = () => {
    if (!selectedReport?.content) return
    navigator.clipboard.writeText(selectedReport.content)
    toast.success('内容已复制')
  }
  
  const handleDownload = () => {
    if (!selectedReport?.content) return
    const blob = new Blob([selectedReport.content], { type: 'text/markdown' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `日报-${formatDate(selectedReport.report_date)}.md`
    link.click()
    URL.revokeObjectURL(url)
    toast.success('下载已开始')
  }
  
  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
      </div>
    )
  }
  
  return (
    <div className="flex gap-6 h-[calc(100vh-8rem)]">
      {/* 日报列表 */}
      <Card className="w-72 flex-shrink-0 overflow-hidden flex flex-col">
        <div className="p-4 border-b border-white/5">
          <h2 className="font-semibold text-text-primary">历史日报</h2>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {reports.length === 0 ? (
            <p className="text-text-secondary text-center py-8 text-sm">
              暂无日报
            </p>
          ) : (
            <div className="space-y-1">
              {reports.map((report) => (
                <button
                  key={report.id}
                  onClick={() => {
                    setSelectedReport(report)
                    navigate(`/reports/${report.id}`)
                  }}
                  className={`w-full text-left p-3 rounded-xl transition-colors ${
                    selectedReport?.id === report.id
                      ? 'bg-primary/10 text-primary'
                      : 'hover:bg-white/5 text-text-secondary'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <Calendar className="w-4 h-4" />
                    <span className="text-sm">{formatDate(report.report_date)}</span>
                  </div>
                  {report.productivity_score && (
                    <div className="mt-1 text-xs">
                      效率: {report.productivity_score}%
                    </div>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>
      </Card>
      
      {/* 日报详情 */}
      <Card className="flex-1 overflow-hidden flex flex-col">
        {selectedReport ? (
          <>
            {/* 头部 */}
            <div className="p-6 border-b border-white/5 flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div className="p-2 rounded-xl bg-primary/20">
                  <FileText className="w-5 h-5 text-primary" />
                </div>
                <div>
                  <h1 className="text-xl font-semibold text-text-primary">
                    {formatDate(selectedReport.report_date)} 日报
                  </h1>
                  <p className="text-sm text-text-secondary">
                    {selectedReport.status === 'draft' ? '草稿' : '已发布'}
                  </p>
                </div>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  icon={regenerating ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                  onClick={handleRegenerate}
                  disabled={regenerating}
                >
                  {regenerating ? '生成中' : '重新生成'}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<Copy className="w-4 h-4" />}
                  onClick={handleCopyContent}
                >
                  复制
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<Download className="w-4 h-4" />}
                  onClick={handleDownload}
                >
                  下载
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<Share2 className="w-4 h-4" />}
                  onClick={handleShare}
                >
                  分享
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  icon={<Trash2 className="w-4 h-4" />}
                  onClick={handleDelete}
                >
                  删除
                </Button>
              </div>
            </div>
            
            {/* 生成进度 */}
            {regenerating && (
              <div className="px-6 py-4 bg-primary/5 border-b border-white/5">
                <div className="flex items-center gap-3 mb-3">
                  <Loader2 className="w-5 h-5 text-primary animate-spin" />
                  <span className="text-text-primary font-medium">
                    {STAGE_LABELS[regeneratingStage] || '准备中'}
                  </span>
                </div>
                
                {/* 进度条 */}
                <div className="w-full h-2 bg-white/10 rounded-full overflow-hidden mb-2">
                  <motion.div
                    className="h-full bg-gradient-to-r from-primary to-purple-500 rounded-full"
                    initial={{ width: 0 }}
                    animate={{ width: `${regeneratingProgress * 100}%` }}
                    transition={{ duration: 0.3, ease: 'easeOut' }}
                  />
                </div>
                
                <p className="text-sm text-text-secondary">
                  {regeneratingMessage || '正在初始化...'}
                </p>
                
                {/* 阶段指示器 */}
                <div className="flex items-center justify-between mt-3 px-2">
                  {['loading', 'analyzing', 'summarizing', 'finalizing'].map((stage, index) => {
                    const isActive = regeneratingStage === stage
                    const isPast = ['loading', 'analyzing', 'summarizing', 'finalizing'].indexOf(regeneratingStage) > index
                    return (
                      <div key={stage} className="flex flex-col items-center">
                        <div className={`w-3 h-3 rounded-full transition-colors ${
                          isActive ? 'bg-primary' : isPast ? 'bg-primary/60' : 'bg-white/20'
                        }`} />
                        <span className={`text-xs mt-1 ${
                          isActive ? 'text-primary' : isPast ? 'text-text-secondary' : 'text-text-muted'
                        }`}>
                          {STAGE_LABELS[stage]}
                        </span>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
            
            {/* 内容 */}
            <div className="flex-1 overflow-y-auto p-6">
              <div className="prose prose-invert max-w-none">
                <ReactMarkdown>{selectedReport.content}</ReactMarkdown>
              </div>
            </div>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <FileText className="w-12 h-12 text-text-muted mx-auto mb-4" />
              <p className="text-text-secondary">选择一份日报查看</p>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}

