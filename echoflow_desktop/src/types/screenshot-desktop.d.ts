/**
 * Type declarations for screenshot-desktop
 */
declare module 'screenshot-desktop' {
  interface ScreenshotOptions {
    format?: 'png' | 'jpg'
    screen?: number | string
    filename?: string
  }

  function screenshot(options?: ScreenshotOptions): Promise<Buffer>
  
  namespace screenshot {
    function listDisplays(): Promise<Array<{
      id: string | number
      name: string
    }>>
    function all(): Promise<Buffer[]>
  }

  export = screenshot
}

