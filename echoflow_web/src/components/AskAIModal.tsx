import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Send, Sparkles, Loader2 } from 'lucide-react'
import { api } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'

interface AskAIModalProps {
  isOpen: boolean
  onClose: () => void
  imageUrl?: string
  context?: string
  timestamp?: string
}

export function AskAIModal({ isOpen, onClose, imageUrl, context, timestamp }: AskAIModalProps) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [loading, setLoading] = useState(false)
  
  const presetQuestions = [
    '这张截图里发生了什么？',
    '帮我总结这个页面的内容',
    '这个时间我在做什么项目？',
    '识别屏幕上的文字内容',
  ]
  
  const handleAsk = async (q?: string) => {
    const finalQuestion = q || question
    if (!finalQuestion.trim()) return
    
    setLoading(true)
    setAnswer('')
    
    try {
      const response = await api.post('/search/ask', {
        question: `关于 ${timestamp ? formatDateTime(timestamp) : '这张截图'} 的问题：${finalQuestion}`,
        context: context || undefined,
        include_history: true
      })
      
      setAnswer(response.data.answer)
    } catch (error) {
      setAnswer('抱歉，处理您的问题时出错了。请稍后再试。')
    } finally {
      setLoading(false)
    }
  }
  
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleAsk()
    }
  }
  
  const handleClose = () => {
    setQuestion('')
    setAnswer('')
    onClose()
  }
  
  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4"
          onClick={handleClose}
        >
          <motion.div
            initial={{ scale: 0.95, y: 20 }}
            animate={{ scale: 1, y: 0 }}
            exit={{ scale: 0.95, y: 20 }}
            className="w-full max-w-2xl bg-surface rounded-2xl overflow-hidden border border-white/10"
            onClick={(e) => e.stopPropagation()}
          >
            {/* 头部 */}
            <div className="p-4 border-b border-white/5 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-xl bg-primary/20">
                  <Sparkles className="w-5 h-5 text-primary" />
                </div>
                <div>
                  <h3 className="font-semibold text-text-primary">询问 AI</h3>
                  <p className="text-xs text-text-secondary">
                    {timestamp ? formatDateTime(timestamp) : '关于当前截图'}
                  </p>
                </div>
              </div>
              <button
                onClick={handleClose}
                className="p-2 hover:bg-white/5 rounded-xl transition-colors"
              >
                <X className="w-5 h-5 text-text-secondary" />
              </button>
            </div>
            
            {/* 预览 + 内容 */}
            <div className="p-4 flex gap-4">
              {/* 图片预览 */}
              {imageUrl && (
                <div className="w-48 flex-shrink-0">
                  <img
                    src={imageUrl}
                    alt="Screenshot"
                    className="w-full aspect-video object-cover rounded-xl"
                  />
                </div>
              )}
              
              {/* 问答区域 */}
              <div className="flex-1 space-y-4">
                {/* 快捷问题 */}
                <div className="flex flex-wrap gap-2">
                  {presetQuestions.map((q) => (
                    <button
                      key={q}
                      onClick={() => handleAsk(q)}
                      disabled={loading}
                      className="px-3 py-1.5 text-xs rounded-full bg-white/5 text-text-secondary hover:bg-white/10 hover:text-text-primary transition-colors disabled:opacity-50"
                    >
                      {q}
                    </button>
                  ))}
                </div>
                
                {/* AI 回答 */}
                {(answer || loading) && (
                  <div className="p-4 rounded-xl bg-white/5 min-h-[100px]">
                    {loading ? (
                      <div className="flex items-center gap-2 text-text-secondary">
                        <Loader2 className="w-4 h-4 animate-spin" />
                        <span>AI 思考中...</span>
                      </div>
                    ) : (
                      <p className="text-text-primary whitespace-pre-wrap">{answer}</p>
                    )}
                  </div>
                )}
              </div>
            </div>
            
            {/* 输入区域 */}
            <div className="p-4 border-t border-white/5">
              <div className="flex gap-3">
                <input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="输入你的问题..."
                  className="flex-1 px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary"
                  disabled={loading}
                />
                <button
                  onClick={() => handleAsk()}
                  disabled={!question.trim() || loading}
                  className="px-4 py-3 rounded-xl bg-primary hover:bg-primary-hover text-white disabled:opacity-50 transition-colors flex items-center gap-2"
                >
                  {loading ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Send className="w-5 h-5" />
                  )}
                </button>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

