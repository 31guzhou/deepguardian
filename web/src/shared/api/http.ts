/**
 * DG 前端唯一 HTTP 出口（v2 §5.2）。
 * - single instance / same-origin 可选；每次请求带 X-Request-Id。
 * - 响应包裹 {code,message,request_id,data,details}；非 0 抛 ApiError。
 * - 仅 GET 的 502/503/504 重试 ≤2 次（抖动退避）；检测类 POST 永不自动重试。
 * - 30s 超时 + AbortController；路由离开时可 abort。
 * 过渡期：services/api.ts 仍保留旧实现，W3 页面迁移完成后删除。
 */
declare global {
  interface ImportMetaEnv {
    readonly VITE_API_BASE_URL?: string;
  }
}

const RAW_API_BASE: string = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');
export const API_BASE: string = RAW_API_BASE === 'same-origin' ? '' : RAW_API_BASE || 'http://127.0.0.1:8080';

export const TOKEN_STORAGE_KEY = 'dg_token';
export const API_KEY_STORAGE_KEY = 'dg_api_key';
const DEFAULT_TIMEOUT_MS = 30_000;
const RETRYABLE = new Set([502, 503, 504]);

export interface ApiErrorOptions {
  code: number;
  details?: Record<string, unknown> | null;
  requestId?: string;
  status?: number;
}

export class ApiError extends Error {
  readonly code: number;
  readonly details?: Record<string, unknown> | null;
  readonly requestId?: string;
  readonly status: number;

  constructor(message: string, options: ApiErrorOptions) {
    super(message);
    this.name = 'ApiError';
    this.code = options.code;
    this.details = options.details ?? null;
    this.requestId = options.requestId;
    this.status = options.status ?? options.code;
  }

  get isNotImplemented(): boolean {
    return this.code === 501;
  }
}

function readSession(key: string): string | null {
  try {
    return window.sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

export const getToken = (): string | null => readSession(TOKEN_STORAGE_KEY);
export const getApiKey = (): string | null => readSession(API_KEY_STORAGE_KEY);

export function setToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function setApiKey(apiKey: string): void {
  window.sessionStorage.setItem(API_KEY_STORAGE_KEY, apiKey);
}

export function clearToken(): void {
  try {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    /* 隐私模式：忽略 */
  }
}

export function clearApiKey(): void {
  try {
    window.sessionStorage.removeItem(API_KEY_STORAGE_KEY);
  } catch {
    /* 同上 */
  }
}

let requestSeq = 0;

/** X-Request-Id：UUID 优先；无 crypto.randomUUID 时用时间戳+自增序号。 */
export function newRequestId(): string {
  const maybeCrypto = globalThis.crypto as Crypto | undefined;
  if (maybeCrypto && typeof maybeCrypto.randomUUID === 'function') {
    return maybeCrypto.randomUUID();
  }
  requestSeq += 1;
  return `web-${Date.now().toString(36)}-${requestSeq.toString(36)}`;
}

export function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = { 'X-Request-Id': newRequestId() };
  const apiKey = getApiKey();
  if (apiKey) headers['X-Api-Key'] = apiKey;
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

export function apiUrl(pathOrUrl: string): string {
  if (!pathOrUrl) return '';
  if (/^https?:\/\//i.test(pathOrUrl) || pathOrUrl.startsWith('data:')) return pathOrUrl;
  if (!API_BASE) return pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`;
  return `${API_BASE}${pathOrUrl.startsWith('/') ? '' : '/'}${pathOrUrl}`;
}

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  json?: unknown;
  body?: BodyInit | null;
  timeoutMs?: number;
}

interface Envelope<T> {
  code: number;
  message: string;
  request_id?: string;
  data?: T | null;
  details?: Record<string, unknown> | null;
}

function parseEnvelope<T>(text: string, httpStatus: number): Envelope<T> {
  try {
    const parsed = JSON.parse(text) as Envelope<T>;
    if (parsed && typeof parsed === 'object') return parsed;
  } catch {
    /* 非 JSON：按 HTTP 失败处理 */
  }
  throw new ApiError(`后端返回非 JSON（HTTP ${httpStatus}）`, { code: httpStatus, status: httpStatus });
}

function unwrap<T>(envelope: Envelope<T>, httpStatus: number): T {
  if (envelope.code !== 0 || httpStatus >= 400) {
    throw new ApiError(envelope.message || 'request_failed', {
      code: envelope.code || httpStatus,
      details: envelope.details ?? null,
      requestId: envelope.request_id,
      status: httpStatus,
    });
  }
  return envelope.data as T;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function shouldRetry(method: string, status: number, attempt: number): boolean {
  return method.toUpperCase() === 'GET' && RETRYABLE.has(status) && attempt < 2;
}

/** 统一请求：JSON 收发 + 错误包裹解析 + GET 有限重试。 */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { json, headers: extraHeaders, body: rawBody, timeoutMs = DEFAULT_TIMEOUT_MS, ...rest } = options;
  const method = (rest.method ?? 'GET').toString();
  const headers = { ...authHeaders(), ...(extraHeaders as Record<string, string> | undefined) };
  let body = rawBody ?? null;
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(json);
  }

  for (let attempt = 0; ; attempt += 1) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(apiUrl(path), { ...rest, headers, body, signal: controller.signal });
      const text = await response.text();
      if (shouldRetry(method, response.status, attempt)) {
        await sleep(100 * 2 ** attempt + (Date.now() % 100));
        continue;
      }
      return unwrap<T>(parseEnvelope<T>(text, response.status), response.status);
    } catch (error) {
      if (error instanceof ApiError) throw error;
      if ((error as Error).name === 'AbortError') {
        throw new ApiError('请求超时', { code: 0, status: 0 });
      }
      if (method.toUpperCase() === 'GET' && attempt < 2) {
        await sleep(100 * 2 ** attempt);
        continue;
      }
      throw new ApiError('网络错误：无法连接后端', { code: 0, status: 0 });
    } finally {
      clearTimeout(timer);
    }
  }
}

/** 取 HTML/纯文本响应（报告导出用）。 */
export async function requestText(path: string, options: RequestOptions = {}): Promise<string> {
  const headers = { ...authHeaders(), ...(options.headers as Record<string, string> | undefined) };
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(apiUrl(path), { ...options, headers, signal: controller.signal });
    const text = await response.text();
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try {
        const envelope = JSON.parse(text) as Envelope<unknown>;
        if (envelope && envelope.message) message = envelope.message;
      } catch {
        /* 保持 HTTP 状态文案 */
      }
      throw new ApiError(message, { code: response.status, status: response.status });
    }
    return text;
  } finally {
    clearTimeout(timer);
  }
}

export type ProgressHandler = (percent: number, loaded: number, total: number) => void;

/** XHR 上传：onprogress 真实进度；signal 触发 abort（路由离开/重选文件）。 */
export function uploadXHR<T>(
  path: string,
  form: FormData,
  onProgress?: ProgressHandler,
  signal?: AbortSignal,
): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', apiUrl(path), true);
    const headers = authHeaders();
    Object.keys(headers).forEach((key) => xhr.setRequestHeader(key, headers[key]));
    if (onProgress) {
      xhr.upload.onprogress = (event: ProgressEvent) => {
        const total = event.lengthComputable ? event.total : 0;
        const percent = total > 0 ? Math.min(100, Math.round((event.loaded / total) * 100)) : 0;
        onProgress(percent, event.loaded, total);
      };
    }
    const abort = () => xhr.abort();
    signal?.addEventListener('abort', abort, { once: true });
    const cleanup = () => signal?.removeEventListener('abort', abort);
    xhr.onload = () => {
      cleanup();
      try {
        resolve(unwrap<T>(parseEnvelope<T>(xhr.responseText, xhr.status), xhr.status));
      } catch (error) {
        reject(error);
      }
    };
    xhr.onerror = () => {
      cleanup();
      reject(new ApiError('网络错误：无法连接后端', { code: 0, status: 0 }));
    };
    xhr.ontimeout = () => {
      cleanup();
      reject(new ApiError('请求超时', { code: 0, status: 0 }));
    };
    xhr.onabort = () => {
      cleanup();
      reject(new ApiError('请求已取消', { code: 0, status: 0 }));
    };
    xhr.send(form);
  });
}