/**
 * 隐私服务
 * 负责检测黑名单应用、敏感内容
 */
import { exec } from 'child_process'
import { promisify } from 'util'
import Store from 'electron-store'
import { StoreSchema } from './types'

const execAsync = promisify(exec)

interface WindowInfo {
  appName?: string
  windowTitle?: string
  bundleId?: string
}

export class PrivacyService {
  private store: Store<StoreSchema>

  constructor(store: Store<StoreSchema>) {
    this.store = store
  }

  /**
   * 获取当前活跃窗口信息
   */
  async getActiveWindowInfo(): Promise<WindowInfo> {
    try {
      if (process.platform === 'darwin') {
        return await this.getMacActiveWindow()
      } else if (process.platform === 'win32') {
        return await this.getWindowsActiveWindow()
      } else {
        return await this.getLinuxActiveWindow()
      }
    } catch (error) {
      console.error('[Privacy] Failed to get active window:', error)
      return {}
    }
  }

  /**
   * macOS: 获取活跃窗口
   */
  private async getMacActiveWindow(): Promise<WindowInfo> {
    const script = `
      tell application "System Events"
        set frontApp to first application process whose frontmost is true
        set appName to name of frontApp
        set bundleId to bundle identifier of frontApp
        set windowTitle to ""
        try
          set windowTitle to name of front window of frontApp
        end try
        return appName & "|||" & bundleId & "|||" & windowTitle
      end tell
    `
    
    const { stdout } = await execAsync(`osascript -e '${script}'`)
    const parts = stdout.trim().split('|||')
    
    return {
      appName: parts[0] || undefined,
      bundleId: parts[1] || undefined,
      windowTitle: parts[2] || undefined
    }
  }

  /**
   * Windows: 获取活跃窗口
   */
  private async getWindowsActiveWindow(): Promise<WindowInfo> {
    // 使用 PowerShell 获取活跃窗口
    const script = `
      Add-Type @"
        using System;
        using System.Runtime.InteropServices;
        public class User32 {
          [DllImport("user32.dll")]
          public static extern IntPtr GetForegroundWindow();
          [DllImport("user32.dll")]
          public static extern int GetWindowText(IntPtr hWnd, System.Text.StringBuilder text, int count);
          [DllImport("user32.dll")]
          public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
        }
"@
      $hwnd = [User32]::GetForegroundWindow()
      $title = New-Object System.Text.StringBuilder(256)
      [User32]::GetWindowText($hwnd, $title, 256)
      $processId = 0
      [User32]::GetWindowThreadProcessId($hwnd, [ref]$processId)
      $process = Get-Process -Id $processId
      "$($process.ProcessName)|||$($title.ToString())"
    `
    
    const { stdout } = await execAsync(`powershell -Command "${script}"`)
    const parts = stdout.trim().split('|||')
    
    return {
      appName: parts[0] || undefined,
      windowTitle: parts[1] || undefined
    }
  }

  /**
   * Linux: 获取活跃窗口
   */
  private async getLinuxActiveWindow(): Promise<WindowInfo> {
    try {
      // 使用 xdotool
      const { stdout: windowId } = await execAsync('xdotool getactivewindow')
      const { stdout: windowName } = await execAsync(`xdotool getwindowname ${windowId.trim()}`)
      const { stdout: windowPid } = await execAsync(`xdotool getwindowpid ${windowId.trim()}`)
      const { stdout: processName } = await execAsync(`ps -p ${windowPid.trim()} -o comm=`)
      
      return {
        appName: processName.trim(),
        windowTitle: windowName.trim()
      }
    } catch {
      return {}
    }
  }

  /**
   * 检查当前应用是否在黑名单中
   */
  async isCurrentAppBlacklisted(): Promise<boolean> {
    const windowInfo = await this.getActiveWindowInfo()
    const appBlacklist = (this.store.get('appBlacklist') as string[]) || []
    const domainBlacklist = (this.store.get('domainBlacklist') as string[]) || []

    // 检查应用名
    if (windowInfo.appName) {
      const appName = windowInfo.appName.toLowerCase()
      for (const blacklisted of appBlacklist) {
        if (appName.includes(blacklisted.toLowerCase())) {
          return true
        }
      }
    }

    // 检查 bundle ID (macOS)
    if (windowInfo.bundleId) {
      const bundleId = windowInfo.bundleId.toLowerCase()
      for (const blacklisted of appBlacklist) {
        if (bundleId.includes(blacklisted.toLowerCase())) {
          return true
        }
      }
    }

    // 检查窗口标题中的域名
    if (windowInfo.windowTitle) {
      const title = windowInfo.windowTitle.toLowerCase()
      for (const domain of domainBlacklist) {
        // 支持通配符 *.bank.com
        const pattern = domain.replace(/\*/g, '.*').toLowerCase()
        if (new RegExp(pattern).test(title)) {
          return true
        }
      }
    }

    return false
  }

  /**
   * 检测是否包含敏感信息（信用卡号、密码框等）
   * TODO: 实现更复杂的检测逻辑
   */
  detectSensitiveContent(ocrText: string): boolean {
    // 信用卡号模式（Luhn 算法验证）
    const creditCardPattern = /\b(?:\d[ -]*?){13,16}\b/g
    const matches = ocrText.match(creditCardPattern)
    
    if (matches) {
      for (const match of matches) {
        const digits = match.replace(/\D/g, '')
        if (this.luhnCheck(digits)) {
          return true
        }
      }
    }

    // 密码相关关键词
    const passwordKeywords = ['password', 'passcode', 'pin', '密码', '口令']
    for (const keyword of passwordKeywords) {
      if (ocrText.toLowerCase().includes(keyword)) {
        return true
      }
    }

    return false
  }

  /**
   * Luhn 算法验证信用卡号
   */
  private luhnCheck(cardNumber: string): boolean {
    if (cardNumber.length < 13 || cardNumber.length > 19) {
      return false
    }

    let sum = 0
    let isEven = false

    for (let i = cardNumber.length - 1; i >= 0; i--) {
      let digit = parseInt(cardNumber[i], 10)

      if (isEven) {
        digit *= 2
        if (digit > 9) {
          digit -= 9
        }
      }

      sum += digit
      isEven = !isEven
    }

    return sum % 10 === 0
  }
}

