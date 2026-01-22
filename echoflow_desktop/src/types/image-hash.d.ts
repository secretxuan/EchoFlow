/**
 * Type declarations for image-hash
 */
declare module 'image-hash' {
  interface ImageHashOptions {
    data: Buffer | string
    ext?: string
  }

  type ImageHashCallback = (error: Error | null, hash: string) => void

  export function imageHash(
    options: ImageHashOptions,
    bits: number,
    precise: boolean,
    callback: ImageHashCallback
  ): void

  export function imageHash(
    imagePath: string,
    bits: number,
    precise: boolean,
    callback: ImageHashCallback
  ): void
}

