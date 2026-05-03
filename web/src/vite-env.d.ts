/// <reference types="vite/client" />

/** Chromium File System Access（部分 DOM lib 未收录） */
interface Window {
  showDirectoryPicker(options?: { mode?: "read" | "readwrite" }): Promise<FileSystemDirectoryHandle>;
}

interface FileSystemDirectoryHandle {
  entries(): AsyncIterableIterator<[string, FileSystemHandle]>;
}

interface ImportMetaEnv {
  readonly VITE_API_PROXY_TARGET?: string;
  /** 构建后静态页直连 uniflo serve 时使用，如 http://127.0.0.1:8900 */
  readonly VITE_API_BASE_URL?: string;
  /** 覆盖服务端 DBMS 前端鉴权范围：off | settings | full（非空时优先于 /api/runtime/status） */
  readonly VITE_DBMS_AUTH_SCOPE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
