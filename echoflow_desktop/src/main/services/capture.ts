/**
 * 截图捕获服务
 * 负责定时截图、智能去重、本地 OCR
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

export class CaptureService {
  private store: Store<StoreSchema>
  private uploadService: UploadService
  private privacyService: PrivacyService
  private captureInterval: NodeJS.Timeout | null = null
  private lastPHash: string = ''
  private recentCaptures: CaptureRecord[] = []
  private readonly MAX_RECENT = 10
  private readonly SIMILARITY_THRESHOLD = 0.95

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
   * 启动截图服务
   */
  start() {
    if (this.captureInterval) {
      return
    }

    const interval = (this.store.get('captureInterval') as number) || 5000
    console.log(`[Capture] Starting capture service with ${interval}ms interval`)
    
    this.captureInterval = setInterval(() => {
      this.captureFrame()
    }, interval)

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
   * 捕获一帧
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
      
      // 检查相似度（智能去重）
      if (this.shouldSkip(pHash)) {
        console.log('[Capture] Frame too similar, skipping')
        return
      }

      // 更新 lastPHash
      this.lastPHash = pHash

      // 压缩为 WebP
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

      // 本地 OCR（可选，如果需要的话）
      // const ocrText = await this.performOCR(imgBuffer)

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
        windowTitle: windowInfo.windowTitle
      })

      record.uploaded = uploaded

      console.log(`[Capture] Frame captured and ${uploaded ? 'uploaded' : 'upload failed'}`)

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
      // 转为 8x8 灰度图
      const { data } = await sharp(imgBuffer)
        .resize(9, 8, { fit: 'fill' })
        .grayscale()
        .raw()
        .toBuffer({ resolveWithObject: true })

      // 计算差值哈希 (dHash)
      let hash = ''
      for (let y = 0; y < 8; y++) {
        for (let x = 0; x < 8; x++) {
          const left = data[y * 9 + x]
          const right = data[y * 9 + x + 1]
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
   * 判断是否应该跳过（基于汉明距离）
   */
  private shouldSkip(currentHash: string): boolean {
    if (!this.lastPHash) {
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
   * 获取最近的截图记录
   */
  getRecentCaptures(): CaptureRecord[] {
    return this.recentCaptures
  }
}

