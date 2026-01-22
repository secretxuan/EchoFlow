import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Search as SearchIcon, 
  Send, 
  Sparkles, 
  Clock,
  Image as ImageIcon
} from 'lucide-react'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { Input } from '@/components/Input'
import { api } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'

interface Message {
  type: 'user' | 'assistant'
  content: string
  events?: any[]
}

export default function SearchPage() {
  const [query, setQuery] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(false)
  
  const handleSearch = async () => {
    if (!query.trim() || loading) return
    
    const userMessage = query.trim()
    setQuery('')
    setMessages((prev) => [...prev, { type: 'user', content: userMessage }])
    setLoading(true)
    
    try {
      const response = await api.post('/search/ask', {
        question: userMessage,
        include_history: true
      })
      
      setMessages((prev) => [
        ...prev,
        {
          type: 'assistant',
          content: response.data.answer,
          events: response.data.related_events
        }
      ])
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          type: 'assistant',
          content: '抱歉，搜索时出现了问题。请稍后重试。'
        }
      ])
    } finally {
      setLoading(false)
    }
  }
  
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSearch()
    }
  }
  
  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col">
      {/* 标题 */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-text-primary">全知搜索</h1>
        <p className="text-text-secondary">用自然语言搜索你的记忆</p>
      </div>
      
      {/* 消息区域 */}
      <Card className="flex-1 flex flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center">
              <div className="w-16 h-16 rounded-2xl bg-primary/20 flex items-center justify-center mb-4">
                <Sparkles className="w-8 h-8 text-primary" />
              </div>
              <h3 className="text-lg font-medium text-text-primary mb-2">
                开始搜索
              </h3>
              <p className="text-text-secondary max-w-md">
                试试问我："上周我在做什么项目？"或者"找出我和 Mike 讨论的会议"
              </p>
              
              <div className="flex flex-wrap gap-2 mt-6 justify-center">
                {[
                  '昨天我看的那个网页',
                  '上周的会议内容',
                  '最近编辑的文档'
                ].map((suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => setQuery(suggestion)}
                    className="px-4 py-2 rounded-full bg-white/5 text-text-secondary hover:bg-white/10 transition-colors text-sm"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <AnimatePresence>
              {messages.map((message, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[80%] rounded-2xl p-4 ${
                      message.type === 'user'
                        ? 'bg-primary text-white'
                        : 'bg-white/5 text-text-primary'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{message.content}</p>
                    
                    {/* 相关截图 */}
                    {message.events && message.events.length > 0 && (
                      <div className="mt-4 space-y-2">
                        <p className="text-sm text-text-secondary flex items-center gap-2">
                          <ImageIcon className="w-4 h-4" />
                          相关记录
                        </p>
                        <div className="flex gap-2 overflow-x-auto">
                          {message.events.slice(0, 3).map((event: any) => (
                            <div
                              key={event.id}
                              className="flex-shrink-0 w-32 rounded-lg overflow-hidden bg-black/20"
                            >
                              {event.thumbnail_url ? (
                                <img
                                  src={event.thumbnail_url}
                                  alt=""
                                  className="w-full aspect-video object-cover"
                                />
                              ) : (
                                <div className="w-full aspect-video flex items-center justify-center">
                                  <Clock className="w-6 h-6 text-text-muted" />
                                </div>
                              )}
                              <div className="p-2">
                                <p className="text-xs text-text-secondary truncate">
                                  {formatDateTime(event.timestamp)}
                                </p>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
              
              {loading && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="flex justify-start"
                >
                  <div className="bg-white/5 rounded-2xl p-4">
                    <div className="flex gap-1">
                      <span className="w-2 h-2 bg-primary rounded-full animate-bounce" />
                      <span className="w-2 h-2 bg-primary rounded-full animate-bounce delay-100" />
                      <span className="w-2 h-2 bg-primary rounded-full animate-bounce delay-200" />
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          )}
        </div>
        
        {/* 输入区域 */}
        <div className="p-4 border-t border-white/5">
          <div className="flex gap-3">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="问我任何关于你屏幕历史的问题..."
              className="flex-1 px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary"
            />
            <Button
              onClick={handleSearch}
              disabled={!query.trim() || loading}
              icon={<Send className="w-4 h-4" />}
            >
              发送
            </Button>
          </div>
        </div>
      </Card>
    </div>
  )
}

