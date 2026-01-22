import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { 
  FileText, 
  Share2, 
  Download, 
  Trash2,
  Calendar,
  Copy
} from 'lucide-react'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { api } from '@/lib/api'
import { formatDate } from '@/lib/utils'
import { toast } from '@/stores/toast'
import ReactMarkdown from 'react-markdown'

export default function ReportPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [reports, setReports] = useState<any[]>([])
  const [selectedReport, setSelectedReport] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  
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

