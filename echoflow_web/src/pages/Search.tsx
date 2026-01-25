import { useState, useRef, useCallback, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Send, 
  Sparkles, 
  Clock,
  Image as ImageIcon,
  Loader2,
  Plus,
  MessageSquare,
  Trash2,
  ChevronLeft,
  Search as SearchIcon
} from 'lucide-react'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { api } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'

interface Message {
  id: string
  type: 'user' | 'assistant'
  content: string
  events?: any[]
  isStreaming?: boolean
  thoughtSteps?: ThoughtStep[]
}

interface ThoughtStep {
  step: string
  message: string
  details?: any
  isComplete?: boolean
}

interface ChatSession {
  id: string
  title: string
  message_count: number
  updated_at: string
}

export default function SearchPage() {
  const [query, setQuery] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(false)
  const [currentThought, setCurrentThought] = useState<string>('')
  const abortControllerRef = useRef<AbortController | null>(null)
  
  // 会话管理
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null)
  const [showSidebar, setShowSidebar] = useState(true)
  const [loadingSessions, setLoadingSessions] = useState(true)
  const [loadingSession, setLoadingSession] = useState(false)
  
  const messagesEndRef = useRef<HTMLDivElement>(null)
  
  // 加载会话列表
  const loadSessions = useCallback(async () => {
    try {
      const response = await api.get('/search/sessions')
      setSessions(response.data.items || [])
    } catch (error) {
      console.error('[Search] Failed to load sessions:', error)
    } finally {
      setLoadingSessions(false)
    }
  }, [])
  
  // 加载会话消息
  const loadSessionMessages = useCallback(async (sessionId: string) => {
    // 切换会话前中止正在进行的流式请求，避免写入旧会话
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }

    setLoadingSession(true)
    setCurrentSessionId(sessionId)
    setMessages([])
    setCurrentThought('')
    setLoading(false)

    try {
      const response = await api.get(`/search/sessions/${sessionId}`)
      const sessionData = response.data
      
      // 转换消息格式
      const msgs: Message[] = sessionData.messages.map((m: any) => ({
        id: m.id,
        type: m.role === 'user' ? 'user' : 'assistant',
        content: m.content,
        events: m.extra_data?.related_event_ids ? [] : undefined, // 可以后续加载事件详情
        thoughtSteps: []
      }))
      
      setMessages(msgs)
    } catch (error) {
      console.error('[Search] Failed to load session:', error)
    } finally {
      setLoadingSession(false)
    }
  }, [])
  
  // 创建新会话
  const createNewSession = useCallback(async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }
    setCurrentSessionId(null)
    setMessages([])
    setQuery('')
    setCurrentThought('')
    setLoading(false)
  }, [])
  
  // 删除会话
  const deleteSession = useCallback(async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation()
    try {
      await api.delete(`/search/sessions/${sessionId}`)
      setSessions(prev => prev.filter(s => s.id !== sessionId))
      if (currentSessionId === sessionId) {
        setCurrentSessionId(null)
        setMessages([])
      }
    } catch (error) {
      console.error('[Search] Failed to delete session:', error)
    }
  }, [currentSessionId])
  
  // 初始加载
  useEffect(() => {
    loadSessions()
  }, [loadSessions])
  
  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, currentThought])
  
  // 流式搜索
  const handleStopStreaming = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }
    setLoading(false)
    setCurrentThought('')
    setMessages((prev) => {
      const newMsgs = [...prev]
      const lastMsg = newMsgs[newMsgs.length - 1]
      if (lastMsg && lastMsg.type === 'assistant') {
        lastMsg.isStreaming = false
      }
      return newMsgs
    })
  }, [])

  const handleStreamSearch = useCallback(async (userMessage: string) => {
    const userMsgId = `user-${Date.now()}`
    const assistantMsgId = `assistant-${Date.now()}`
    
    // 添加用户消息
    setMessages((prev) => [...prev, { 
      id: userMsgId,
      type: 'user', 
      content: userMessage 
    }])
    
    // 添加空的助手消息
    setMessages((prev) => [...prev, { 
      id: assistantMsgId,
      type: 'assistant', 
      content: '', 
      isStreaming: true,
      thoughtSteps: []
    }])
    
    setLoading(true)
    setCurrentThought('')
    
    abortControllerRef.current = new AbortController()
    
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
      
      const response = await fetch('/api/v1/search/ask/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'text/event-stream',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          question: userMessage,
          session_id: currentSessionId || undefined
        }),
        signal: abortControllerRef.current.signal
      })
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`)
      }
      
      const reader = response.body?.getReader()
      if (!reader) {
        throw new Error('No reader available')
      }
      
      const decoder = new TextDecoder()
      let buffer = ''
      let accumulatedContent = ''
      let relatedEvents: any[] = []
      const thoughtSteps: ThoughtStep[] = []
      let newSessionId: string | null = null
      
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        
        buffer += decoder.decode(value, { stream: true })
        
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          
          const dataStr = line.slice(6).trim()
          if (!dataStr || dataStr === '[DONE]') continue
          
          try {
            const data = JSON.parse(dataStr)
            
            switch (data.type) {
              case 'thought':
                // 思考步骤 - 收集所有步骤
                const thoughtMsg = data.content?.message || ''
                const isComplete = thoughtMsg.startsWith('✓')
                
                setCurrentThought(thoughtMsg)
                
                // 无论是否完成都记录（用于显示进度）
                if (thoughtMsg) {
                  const existingIdx = thoughtSteps.findIndex(s => s.step === data.step)
                  if (existingIdx >= 0) {
                    // 更新现有步骤
                    thoughtSteps[existingIdx] = {
                      step: data.step,
                      message: thoughtMsg,
                      details: data.content,
                      isComplete
                    }
                  } else {
                    // 添加新步骤
                    thoughtSteps.push({
                      step: data.step,
                      message: thoughtMsg,
                      details: data.content,
                      isComplete
                    })
                  }
                  
                  // 更新消息
                  setMessages((prev) => {
                    const newMsgs = [...prev]
                    const lastMsg = newMsgs[newMsgs.length - 1]
                    if (lastMsg && lastMsg.type === 'assistant') {
                      lastMsg.thoughtSteps = [...thoughtSteps]
                    }
                    return newMsgs
                  })
                }
                break
                
              case 'answer':
                accumulatedContent += data.content || ''
                setMessages((prev) => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.type === 'assistant') {
                    lastMsg.content = accumulatedContent
                    lastMsg.thoughtSteps = [...thoughtSteps]
                  }
                  return newMsgs
                })
                break
                
              case 'related_events':
                relatedEvents = data.content || []
                setMessages((prev) => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.type === 'assistant') {
                    lastMsg.events = relatedEvents
                  }
                  return newMsgs
                })
                break
                
              case 'done':
                // 获取会话ID
                if (data.session_id) {
                  newSessionId = data.session_id
                  setCurrentSessionId(data.session_id)
                }
                
                setMessages((prev) => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.type === 'assistant') {
                    lastMsg.isStreaming = false
                  }
                  return newMsgs
                })
                break
                
              case 'error':
                accumulatedContent = data.content?.message || '对话出错'
                setMessages((prev) => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.type === 'assistant') {
                    lastMsg.content = accumulatedContent
                    lastMsg.isStreaming = false
                  }
                  return newMsgs
                })
                break
            }
          } catch (e) {
            console.warn('[Search] Failed to parse SSE data:', dataStr)
          }
        }
      }
      
      // 刷新会话列表
      if (newSessionId) {
        loadSessions()
      }
      
    } catch (error: any) {
      if (error.name === 'AbortError') {
        return
      }
      
      console.error('[Search] Stream error:', error)
      
      setMessages((prev) => {
        const newMsgs = [...prev]
        const lastMsg = newMsgs[newMsgs.length - 1]
        if (lastMsg && lastMsg.type === 'assistant') {
          lastMsg.content = '抱歉，对话时出现了问题。请稍后重试。'
          lastMsg.isStreaming = false
        }
        return newMsgs
      })
    } finally {
      setLoading(false)
      setCurrentThought('')
      abortControllerRef.current = null
    }
  }, [currentSessionId, loadSessions])
  
  const handleSearch = async () => {
    if (!query.trim() || loading) return
    
    const userMessage = query.trim()
    setQuery('')
    
    await handleStreamSearch(userMessage)
  }
  
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSearch()
    }
  }
  
  // 渲染思考步骤
  const renderThoughtSteps = (steps: ThoughtStep[]) => {
    if (!steps || steps.length === 0) return null
    
    // 只显示已完成的步骤
    const completedSteps = steps.filter(s => s.isComplete)
    
    return (
      <div className="mb-3 space-y-1.5">
        {completedSteps.map((step, idx) => (
          <div key={idx} className="text-text-muted text-sm flex items-start gap-2">
            <span className="text-success flex-shrink-0">✓</span>
            <span>{step.message.replace(/^✓\s*/, '')}</span>
          </div>
        ))}
      </div>
    )
  }
  
  return (
    <div className="h-[calc(100vh-8rem)] flex">
      {/* 侧边栏 - 会话列表 */}
      <AnimatePresence>
        {showSidebar && (
          <motion.div
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: 280, opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            className="h-full border-r border-white/5 flex flex-col overflow-hidden"
          >
            <div className="p-4 border-b border-white/5">
              <Button
                onClick={createNewSession}
                className="w-full justify-center"
                icon={<Plus className="w-4 h-4" />}
              >
                新对话
              </Button>
            </div>
            
            <div className="flex-1 overflow-y-auto p-2">
              {loadingSessions ? (
                <div className="flex justify-center py-8">
                  <Loader2 className="w-6 h-6 animate-spin text-text-muted" />
                </div>
              ) : sessions.length === 0 ? (
                <div className="text-center text-text-muted py-8 text-sm">
                  暂无对话记录
                </div>
              ) : (
                <div className="space-y-1">
                  {sessions.map((session) => (
                    <div
                      key={session.id}
                      onClick={() => loadSessionMessages(session.id)}
                      className={`group flex items-center gap-3 px-3 py-2.5 rounded-lg cursor-pointer transition-colors ${
                        currentSessionId === session.id
                          ? 'bg-primary/20 text-text-primary'
                          : 'hover:bg-white/5 text-text-secondary'
                      }`}
                    >
                      <MessageSquare className="w-4 h-4 flex-shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm truncate">{session.title}</p>
                        <p className="text-xs text-text-muted">
                          {session.message_count} 条消息
                        </p>
                      </div>
                      <button
                        onClick={(e) => deleteSession(session.id, e)}
                        className="opacity-0 group-hover:opacity-100 p-1 hover:bg-white/10 rounded transition-all"
                      >
                        <Trash2 className="w-3.5 h-3.5 text-text-muted hover:text-error" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      
      {/* 主内容区 */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* 标题栏 */}
        <div className="px-6 py-4 border-b border-white/5 flex items-center gap-4">
          <button
            onClick={() => setShowSidebar(!showSidebar)}
            className="p-2 hover:bg-white/5 rounded-lg transition-colors"
          >
            <ChevronLeft className={`w-5 h-5 transition-transform ${showSidebar ? '' : 'rotate-180'}`} />
          </button>
          <div>
            <h1 className="text-xl font-bold text-text-primary flex items-center gap-2">
              <SearchIcon className="w-5 h-5" />
              智能搜索
            </h1>
            <p className="text-sm text-text-secondary">用自然语言搜索你的记忆，支持多轮对话</p>
          </div>
        </div>
        
        {/* 消息区域 */}
        <Card className="flex-1 flex flex-col overflow-hidden m-4 mb-0">
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {loadingSession ? (
              <div className="h-full flex items-center justify-center text-text-secondary">
                <Loader2 className="w-6 h-6 animate-spin mr-2" /> 正在切换对话...
              </div>
            ) : messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center">
                <div className="w-16 h-16 rounded-2xl bg-primary/20 flex items-center justify-center mb-4">
                  <Sparkles className="w-8 h-8 text-primary" />
                </div>
                <h3 className="text-lg font-medium text-text-primary mb-2">
                  开始对话
                </h3>
                <p className="text-text-secondary max-w-md">
                  我可以帮你搜索屏幕历史，也可以和你闲聊。试试问我：
                </p>
                
                <div className="flex flex-wrap gap-2 mt-6 justify-center">
                  {[
                    '昨天我做了什么？',
                    '找找关于前端的内容',
                    '你好，介绍一下自己'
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
                {messages.map((message) => (
                  <motion.div
                    key={message.id}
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
                      {/* 思考步骤 */}
                      {message.type === 'assistant' && renderThoughtSteps(message.thoughtSteps || [])}
                      
                      {/* 当前思考状态 */}
                      {message.isStreaming && !message.content && currentThought && (
                        <div className="flex items-center gap-2 text-text-secondary text-sm mb-2">
                          <Loader2 className="w-4 h-4 animate-spin" />
                          <span>{currentThought}</span>
                        </div>
                      )}
                      
                      {/* 消息内容 */}
                      {message.content && (
                        <p className="whitespace-pre-wrap">
                          {message.content}
                          {message.isStreaming && (
                            <span className="inline-block w-2 h-4 bg-primary ml-1 animate-pulse" />
                          )}
                        </p>
                      )}
                      
                      {/* 相关截图 */}
                      {message.events && message.events.length > 0 && (
                        <div className="mt-4 space-y-2">
                          <p className="text-sm text-text-secondary flex items-center gap-2">
                            <ImageIcon className="w-4 h-4" />
                            相关记录 ({message.events.length})
                          </p>
                          <div className="flex gap-2 overflow-x-auto pb-2">
                            {message.events.slice(0, 5).map((event: any) => (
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
                
                {/* 思考状态气泡 */}
                {loading && messages[messages.length - 1]?.type === 'user' && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="flex justify-start"
                  >
                    <div className="bg-white/5 rounded-2xl p-4">
                      <div className="flex items-center gap-2 text-text-secondary text-sm">
                        <Loader2 className="w-4 h-4 animate-spin" />
                        <span>{currentThought || '正在思考...'}</span>
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            )}
            <div ref={messagesEndRef} />
          </div>
          
          {/* 输入区域 */}
          <div className="p-4 border-t border-white/5">
            <div className="flex gap-3">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="和我对话，或者问我关于屏幕历史的问题..."
                className="flex-1 px-4 py-3 rounded-xl bg-white/5 border border-white/10 text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary"
              />
              {loading ? (
                <Button
                  onClick={handleStopStreaming}
                  variant="secondary"
                  icon={<Loader2 className="w-4 h-4 animate-spin" />}
                >
                  终止
                </Button>
              ) : (
                <Button
                  onClick={handleSearch}
                  disabled={!query.trim() || loading}
                  icon={<Send className="w-4 h-4" />}
                >
                  发送
                </Button>
              )}
            </div>
          </div>
        </Card>
      </div>
    </div>
  )
}
