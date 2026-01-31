/**
 * 截图捕获服务
 * 负责定时截图、智能去重、本地 OCR、VFR 变帧率
 */
import screenshot from 'screenshot-desktop'
import sharp from 'sharp'
import * as crypto from 'crypto'
import Store from 'electron-store'
import { UploadService } from './upload'
import { PrivacyService } from './privacy'
import { StoreSchema } from './types'

interface CaptureRecord {
  timestamp: Date
  pHash: string
  thumbnail: string
  uploaded: boolean
}

interface VFRState {
  currentFPS: number
  lastActivityTime: number
  screenChangeLevel: number
}

export class CaptureService {
  private store: Store<StoreSchema>
  private uploadService: UploadService
  private privacyService: PrivacyService
  private captureInterval: NodeJS.Timeout | null = null
  private lastPHash: string = ''
  private lastKeyframeTime: number = Date.now()
  private recentCaptures: CaptureRecord[] = []
  private readonly MAX_RECENT = 10
  private readonly SIMILARITY_THRESHOLD = 0.90  // 降低阈值，减少误跳过

  // VFR 配置
  private vfrState: VFRState = {
    currentFPS: 1,  // 默认 1fps（低帧率）
    lastActivityTime: Date.now(),
    screenChangeLevel: 0  // 0-10，屏幕变化程度
  }

  private readonly VFR_CONFIG = {
    LOW_FPS: 1,          // 静止时 1fps
    HIGH_FPS: 30,         // 活跃时 30fps（Pro 用户可以是 60）
    HIGH_ACTIVITY_THRESHOLD: 0.15,  // 相似度低于 0.15 视为高活跃
    ACTIVITY_DECAY: 0.95,  // 活跃度衰减系数（每帧）
    MIN_INTERVAL: 1000 / 30,  // 30fps = 33ms
    MAX_INTERVAL: 1000 / 1,   // 1fps = 1000ms
    SAMPLING_INTERVAL: 5,    // 每 5 帧重新评估一次活跃度
  }

  constructor(
    store: Store<StoreSchema>,
    uploadService: UploadService,
    privacyService: PrivacyService
  ) {
    this.store = store
    this.uploadService = uploadService
    this.privacyService = privacyService
  }

  /**
   * 启动截图服务（带 VFR）
   */
  start() {
    if (this.captureInterval) {
      return
    }

    // 初始使用低帧率
    this.vfrState.currentFPS = this.VFR_CONFIG.LOW_FPS
    this.vfrState.lastActivityTime = Date.now()
    this.vfrState.screenChangeLevel = 0

    const initialInterval = 1000 / this.vfrState.currentFPS
    console.log(`[Capture] Starting capture service with VFR enabled (initial: ${this.vfrState.currentFPS}fps, ${initialInterval}ms)`)

    this.captureInterval = setInterval(() => {
      this.captureFrame()
    }, initialInterval)

    // 立即执行一次
    this.captureFrame()
  }

  /**
   * 停止截图服务
   */
  stop() {
    if (this.captureInterval) {
      clearInterval(this.captureInterval)
      this.captureInterval = null
      console.log('[Capture] Capture service stopped')
    }
  }

  /**
   * 捕获一帧（带 VFR 更新和 OCR）
   */
  private async captureFrame() {
    try {
      // 检查是否正在录制
      if (!this.store.get('isRecording')) {
        console.log('[Capture] Recording is paused, skipping')
        return
      }

      // 检查隐私模式
      if (this.store.get('privacyMode')) {
        console.log('[Capture] Privacy mode enabled, skipping')
        return
      }

      // 检查当前应用是否在黑名单中
      const isBlacklisted = await this.privacyService.isCurrentAppBlacklisted()
      if (isBlacklisted) {
        console.log('[Capture] Current app is blacklisted, skipping')
        return
      }

      // 截图
      const imgBuffer = await screenshot({ format: 'png' }) as Buffer
      
      // 计算 pHash
      const pHash = await this.calculatePHash(imgBuffer)
      
      // 计算相似度（用于 VFR 活跃度分析）
      const similarity = this.lastPHash 
        ? this.calculateSimilarity(this.lastPHash, pHash)
        : 0
      
      // 更新 VFR 活跃度
      this.updateVFRState(similarity)
      
      // 检查相似度（智能去重）
      if (this.shouldSkip(pHash)) {
        console.log('[Capture] Frame too similar, skipping')
        return
      }

      // 更新 lastPHash 和关键帧时间
      this.lastPHash = pHash
      this.lastKeyframeTime = Date.now()

      // 压缩为 WebP（复用 sharp 实例）
      const webpBuffer = await sharp(imgBuffer)
        .webp({ quality: 80 })
        .toBuffer()

      // 生成缩略图
      const thumbnailBuffer = await sharp(imgBuffer)
        .resize(200, 200, { fit: 'inside' })
        .webp({ quality: 60 })
        .toBuffer()

      // 获取当前窗口信息
      const windowInfo = await this.privacyService.getActiveWindowInfo()

      // 本地 OCR（提取文本元数据）
      let ocrText: string | undefined
      try {
        ocrText = await this.performOCR(imgBuffer)
        if (ocrText && ocrText.trim()) {
          console.log(`[Capture] OCR extracted ${ocrText.length} chars`)
        }
      } catch (error) {
        console.log('[Capture] OCR failed (optional):', error)
      }

      // 记录
      const record: CaptureRecord = {
        timestamp: new Date(),
        pHash,
        thumbnail: `data:image/webp;base64,${thumbnailBuffer.toString('base64')}`,
        uploaded: false
      }

      // 添加到最近记录
      this.recentCaptures.unshift(record)
      if (this.recentCaptures.length > this.MAX_RECENT) {
        this.recentCaptures.pop()
      }

      // 上传到服务器
      const uploaded = await this.uploadService.uploadFrame({
        imageData: webpBuffer,
        timestamp: record.timestamp,
        pHash,
        appName: windowInfo.appName,
        windowTitle: windowInfo.windowTitle,
        ocrText,
        isSensitive: false  // 可以后续添加敏感内容检测
      })

      record.uploaded = uploaded

      console.log(`[Capture] Frame captured (${this.vfrState.currentFPS}fps) and ${uploaded ? 'uploaded' : 'upload failed'}`)

    } catch (error) {
      console.error('[Capture] Error capturing frame:', error)
    }
  }

  /**
   * 计算图片的感知哈希（简化版 pHash）
   * 使用 sharp 缩小图片后计算差值哈希
   */
  private async calculatePHash(imgBuffer: Buffer): Promise<string> {
    try {
      // 转为 8x8 灰度图（修复：原来是 9x8）
      const { data } = await sharp(imgBuffer)
        .resize(8, 8, { fit: 'fill' })
        .grayscale()
        .raw()
        .toBuffer({ resolveWithObject: true })

      // 计算差值哈希 (dHash)
      let hash = ''
      for (let y = 0; y < 8; y++) {
        for (let x = 0; x < 8; x++) {
          const left = data[y * 8 + x]
          const right = data[y * 8 + x + 1]
          hash += left > right ? '1' : '0'
        }
      }
      
      // 转为16进制
      return BigInt('0b' + hash).toString(16).padStart(16, '0')
    } catch {
      // 如果失败，使用 MD5 作为备选
      return crypto.createHash('md5').update(imgBuffer).digest('hex').slice(0, 16)
    }
  }

  /**
   * 判断是否应该跳过（基于汉明距离和关键帧）
   */
  private shouldSkip(currentHash: string): boolean {
    if (!this.lastPHash) {
      return false
    }

    // 5分钟强制关键帧
    const timeSinceLastKeyframe = Date.now() - this.lastKeyframeTime
    if (timeSinceLastKeyframe > 5 * 60 * 1000) {
      console.log('[Capture] Forced keyframe (5 minutes elapsed)')
      return false
    }

    const similarity = this.calculateSimilarity(this.lastPHash, currentHash)
    return similarity > this.SIMILARITY_THRESHOLD
  }

  /**
   * 计算两个 pHash 的相似度
   */
  private calculateSimilarity(hash1: string, hash2: string): number {
    if (hash1.length !== hash2.length) {
      return 0
    }

    let sameCount = 0
    for (let i = 0; i < hash1.length; i++) {
      if (hash1[i] === hash2[i]) {
        sameCount++
      }
    }

    return sameCount / hash1.length
  }

  /**
   * 更新 VFR 状态（基于屏幕活跃度）
   */
  private updateVFRState(similarity: number): void {
    // 屏幕变化程度 = 1 - 相似度
    const changeLevel = 1 - similarity
    
    // 平滑更新活跃度（指数移动平均）
    this.vfrState.screenChangeLevel = 
      this.vfrState.screenChangeLevel * this.VFR_CONFIG.ACTIVITY_DECAY +
      changeLevel * (1 - this.VFR_CONFIG.ACTIVITY_DECAY)
    
    // 判断是否高活跃状态
    const isHighActivity = this.vfrState.screenChangeLevel > this.VFR_CONFIG.HIGH_ACTIVITY_THRESHOLD
    
    // 更新最后活跃时间
    if (isHighActivity) {
      this.vfrState.lastActivityTime = Date.now()
    }
    
    // 计算目标帧率
    let targetFPS: number
    if (isHighActivity) {
      targetFPS = this.VFR_CONFIG.HIGH_FPS
    } else if (Date.now() - this.vfrState.lastActivityTime > 10000) {
      // 10秒无活动，降低到低帧率
      targetFPS = this.VFR_CONFIG.LOW_FPS
    } else {
      // 保持当前帧率
      targetFPS = this.vfrState.currentFPS
    }
    
    // 帧率变化时调整定时器
    if (targetFPS !== this.vfrState.currentFPS) {
      this.vfrState.currentFPS = targetFPS
      const newInterval = 1000 / targetFPS
      
      console.log(
        `[Capture] VFR: ${targetFPS}fps (activity: ${this.vfrState.screenChangeLevel.toFixed(2)}), ` +
        `new interval: ${newInterval}ms`
      )
      
      // 重置定时器
      if (this.captureInterval) {
        clearInterval(this.captureInterval)
        this.captureInterval = setInterval(() => {
          this.captureFrame()
        }, newInterval)
      }
    }
  }

  /**
   * 执行本地 OCR（使用 Tesseract.js）
   * 提取文本用于元数据上传
   */
  private async performOCR(imgBuffer: Buffer): Promise<string> {
    try {
      // 动态导入 Tesseract.js（减小初始包体积）
      const Tesseract = (await import('tesseract.js')).default
      
      // 识别文本（英文 + 中文）
      const result = await Tesseract.recognize(imgBuffer, 'chi_sim+eng', {
        logger: (m: any) => {
          // 静默模式，不输出日志
          if (m.status === 'recognizing text') {
            console.log(`[OCR] Progress: ${(m.progress * 100).toFixed(0)}%`)
          }
        }
      })
      
      const text = result.data.text || ''
      
      // 清理和过滤
      const cleanedText = text
        .replace(/\s+/g, ' ')  // 合并多余空格
        .replace(/[^\p{L}\p{N}\s]/gu, '')  // 只保留字母和数字
        .trim()
      
      // 只返回前 500 个字符
      return cleanedText.substring(0, 500)
      
    } catch (error: any) {
      console.error('[OCR] Failed to recognize text:', error?.message || error)
      return ''  // 返回空字符串，不影响上传
    }
  }

  /**
   * 获取最近的截图记录
   */
  getRecentCaptures(): CaptureRecord[] {
    return this.recentCaptures
  }
}

