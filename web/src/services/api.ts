/**
 * DG 前端 API 客户端（契约 4.15 / 方案 5.x）
 *
 * 约定：
 * - 基地址 VITE_API_BASE_URL，缺省 http://127.0.0.1:8080（网关）；
 *   构建时设为 "same-origin" 则请求走相对路径（网关同源托管 dist 时用，免 CORS）。
 * - 每次请求带 X-Request-Id；有 sessionStorage dg_api_key 带 X-Api-Key，
 *   有 sessionStorage dg_token 带 Authorization: Bearer。
 * - 响应包裹 {code,message,request_id,data,details}；code!==0 抛 ApiError。
 * - 组件不直连 fetch：只有页面调这些函数，组件收 props（便于 mock）。
 */

declare global {
  interface ImportMetaEnv {
    readonly VITE_API_BASE_URL?: string;
  }
}



/* ---------------------------------------------------------------- 类型 */

export type Verdict = 'real' | 'fake' | 'suspicious' | 'undetermined';

export interface EvidenceImage {
  url: string;
  w: number;
  h: number;
  bytes?: number;
  sha256?: string;
}

/** 归一化到 0-1 的边界框（后端 evidence.boxes 原样）。 */
export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
  score: number;
  area?: number;
}

export interface RationaleItem {
  code: string;
  text: string;
  inputs?: Record<string, unknown>;
}

export interface Timings {
  pre_ms: number;
  deep_ms: number;
  trad_ms: number;
  arb_ms: number;
  evi_ms: number;
  total_ms: number;
}

export interface Metrics {
  calibrated: boolean;
  device?: string;
  backend?: string;
  s1: number;
  s2: number;
  divergence: number;
  w: number;
  stage: string;
  branch?: string;
  need_review?: boolean;
  pair_count?: number;
  cluster_count?: number;
  cluster_area_ratio?: number;
  pixel_cov_deep?: number;
  peak?: number;
  decision?: string;
  notes?: string[];
  [key: string]: unknown;
}

export interface TraditionalData {
  status: string;
  pair_count: number;
  cluster_count: number;
  fallback?: boolean;
  trend_mode?: string;
  keypoint_count?: number;
}

/** POST /v1/detect/image 的 data 段（契约 4.12 / 6）。 */
/** CRAF 证据图谱节点（后端 craf.evidence_graph.nodes[i] 原样）。 */
export interface EvidenceGraphNode {
  id: string;
  kind: 'quality' | 'routing' | 'kernel' | 'evidence' | 'verdict' | string;
  label: string;
  value: Record<string, unknown>;
  source: string;
}

/** CRAF 证据图谱边（why 为后端给出的中文理由）。 */
export interface EvidenceGraphEdge {
  from: string;
  to: string;
  why: string;
}

export interface EvidenceGraph {
  nodes: EvidenceGraphNode[];
  edges?: EvidenceGraphEdge[];
}

/** CRAF 载荷（report.craf；legacy 路径下为 null）。 */
export interface CrafPayload {
  plan?: { kernels?: string[]; dense?: boolean; upscale?: boolean };
  quality?: Record<string, unknown> | null;
  sources?: string[];
  source_scores?: Record<string, number>;
  kernels?: Array<Record<string, unknown>>;
  evidence_graph?: EvidenceGraph | null;
  [key: string]: unknown;
}

export interface DetectionData {
  task_id: string;
  batch_id?: string | null;
  content_type: string;
  scene: string;
  status: string;
  result: Verdict;
  verdict: Verdict;
  is_tampered: boolean;
  confidence: number;
  tampered_ratio: number;
  max_score?: number;
  metrics: Metrics;
  evidence: {
    images: Record<string, EvidenceImage>;
    boxes: Box[];
    timings: Timings;
  };
  rationale: RationaleItem[];
  report_id: string | null;
  created_at: string;
  agents: string[];
  traditional?: TraditionalData;
  degraded?: boolean;
  degraded_reason?: string | null;
  // pipeline._persist_result 附加字段（报告页显示原文件名/体积用）
  filename?: string;
  file_bytes?: number;
  file_sha256?: string;
  image?: { w: number; h: number };
  deep?: Record<string, unknown>;
  craf?: CrafPayload | null;
  chain_json?: ChainStep[];
}

/** POST /v1/detect/batch 的 data 段（202）。 */
export interface BatchResult {
  batch_id: string;
  task_ids: string[];
  count: number;
  status: string;
  created_at: string;
  callback_registered: boolean;
  items: Array<{ task_id: string; filename: string; file_bytes: number; sha256: string }>;
}

/** GET /v1/tasks 行；GET /v1/task/{id} 多出 metrics/evidence/duration_ms。 */
export interface TaskRow {
  task_id: string;
  report_id: string | null;
  status: string;
  content_type: string;
  scene: string;
  error_code?: string | null;
  submitTime?: string;
  completeTime?: string | null;
  created_at?: string;
  started_at?: string | null;
  finished_at?: string | null;
  duration_ms?: number | null;
  metrics?: Metrics | null;
  evidence?: DetectionData['evidence'] | null;
}

export interface ChainStep {
  step: string;
  at?: string;
  sha256?: string;
  report_sha256?: string;
  model_ver?: Record<string, unknown>;
  device?: string;
  backend?: string;
  s1?: number;
  s2?: number;
  w?: number;
  stage?: string;
  branch?: string;
}

/** GET /v1/report/{id} 的 data 段。 */
export interface ReportPayload {
  report_id: string;
  task_id: string;
  verdict: Verdict;
  confidence: number;
  is_tampered: boolean;
  tampered_ratio: number;
  report_sha256: string;
  chain_json: ChainStep[];
  report: DetectionData & { scene_config?: Record<string, unknown> };
  created_at: string;
}

export type ReportFormat = 'json' | 'html' | 'pdf';

export interface StatsPoint {
  date: string;
  total: number;
  success: number;
  failed: number;
}

export interface StatsPayload {
  range_days: number;
  total: number;
  success: number;
  failed: number;
  success_rate: number | null;
  avg_latency_ms: number | null;
  series: StatsPoint[];
}

export interface LoginResult {
  token: string;
  token_type: string;
  expires_in: number;
  tenant: Record<string, unknown>;
}

export interface ApiKeyRow {
  api_key_id: string;
  key_prefix: string;
  role: string;
  quota_month: number;
  status: string;
  created_at: string;
}

export interface ApiKeyCreated extends ApiKeyRow {
  api_key: string;
  notice: string;
}

export interface CapabilityEntry {
  status: 'implemented' | 'planned' | 'not_implemented';
  label: string;
  agents?: string[];
  model?: string;
  evidence?: string[];
  doc?: string;
}

export interface Capabilities {
  content_types: Record<string, CapabilityEntry>;
  channels: Record<string, unknown>;
  limits: Record<string, number>;
  scenes: string[];
  version: string;
}

/* ------------------------------------------------------------ 错误类型与请求基建 */
// W3b：唯一 HTTP 实现收敛到 shared/api/http；本文件只保留接口函数与 DTO。
export {
  ApiError,
  API_BASE,
  TOKEN_STORAGE_KEY,
  API_KEY_STORAGE_KEY,
  apiUrl,
  authHeaders,
  newRequestId,
  getToken,
  setToken,
  clearToken,
  getApiKey,
  setApiKey,
} from '../shared/api/http';
import { request, requestText, uploadXHR, type ProgressHandler } from '../shared/api/http';
export { request, requestText, uploadXHR };
export type { RequestOptions } from '../shared/api/http';
export type { ProgressHandler };

/* -------------------------------------------------------------- 接口 */

/** 单图检测（POST /v1/detect/image，≤10MB）。 */
export function detectImage(file: File, scene = 'free', onProgress?: ProgressHandler): Promise<DetectionData> {
  const form = new FormData();
  form.append('file', file);
  form.append('scene', scene);
  form.append('content_type', 'image');
  return uploadXHR<DetectionData>('/v1/detect/image', form, onProgress);
}

/** 批量检测（POST /v1/detect/batch，≤50 文件；202 + batch_id/task_ids）。 */
export function detectBatch(
  files: File[],
  scene = 'free',
  callbackUrl?: string,
  onProgress?: ProgressHandler,
): Promise<BatchResult> {
  const form = new FormData();
  files.forEach((file) => form.append('files', file));
  form.append('scene', scene);
  if (callbackUrl) form.append('callback_url', callbackUrl);
  return uploadXHR<BatchResult>('/v1/detect/batch', form, onProgress);
}

/** 视频检测（POST /v1/detect/video）：按 1fps 最多抽 6 帧复用图像通道（基线，未校准）。 */
export function detectVideo(file: File, scene = 'free', onProgress?: ProgressHandler): Promise<DetectionData> {
  const form = new FormData();
  form.append('file', file);
  form.append('scene', scene);
  return uploadXHR<DetectionData>('/v1/detect/video', form, onProgress);
}

/** 音频检测（POST /v1/detect/audio）：仅 WAV PCM（无 ffmpeg，mp3 需先转 WAV）。 */
export function detectAudio(file: File, onProgress?: ProgressHandler): Promise<DetectionData> {
  const form = new FormData();
  form.append('file', file);
  return uploadXHR<DetectionData>('/v1/detect/audio', form, onProgress);
}

/** 深度伪造检测（POST /v1/detect/deepfake）：肤色人脸候选 + 经典取证特征（基线，未校准）。 */
export function detectDeepfake(file: File, onProgress?: ProgressHandler): Promise<DetectionData> {
  const form = new FormData();
  form.append('file', file);
  return uploadXHR<DetectionData>('/v1/detect/deepfake', form, onProgress);
}

/** 文本检测（POST /v1/detect/text）：字符 n-gram 重复段落（基线，未校准）。 */
export function detectText(text: string, scene = 'free'): Promise<DetectionData> {
  return request<DetectionData>('/v1/detect/text', { method: 'POST', json: { text, scene } });
}

export function getTask(taskId: string): Promise<TaskRow> {
  return request<TaskRow>(`/v1/task/${encodeURIComponent(taskId)}`);
}

export function listTasks(limit = 50): Promise<{ items: TaskRow[]; total: number }> {
  return request<{ items: TaskRow[]; total: number }>(`/v1/tasks?limit=${encodeURIComponent(String(limit))}`);
}

/** 报告：format=json 返回 ReportPayload；html/pdf 返回原始文本（pdf 后端 501）。 */
export function getReport(reportId: string, format: ReportFormat = 'json'): Promise<ReportPayload | string> {
  const path = `/v1/report/${encodeURIComponent(reportId)}?format=${format}`;
  if (format === 'json') return request<ReportPayload>(path);
  return requestText(path);
}

/** 统计：range 传 30 或 "30d"，后端按天裁剪。 */
export function getStats(range: number | string = 30): Promise<StatsPayload> {
  const days = String(range).replace(/d$/i, '');
  return request<StatsPayload>(`/v1/stats?range=${encodeURIComponent(days)}d`);
}

export function login(username: string, password: string): Promise<LoginResult> {
  return request<LoginResult>('/v1/auth/login', { method: 'POST', json: { username, password } });
}

export function createKey(role = 'editor', quotaMonth?: number): Promise<ApiKeyCreated> {
  return request<ApiKeyCreated>('/v1/keys', {
    method: 'POST',
    json: quotaMonth === undefined ? { role } : { role, quota_month: quotaMonth },
  });
}

export function listKeys(): Promise<{ items: ApiKeyRow[]; total: number }> {
  return request<{ items: ApiKeyRow[]; total: number }>('/v1/keys');
}

export function getCapabilities(): Promise<Capabilities> {
  return request<Capabilities>('/v1/agent/capabilities');
}

export const api = {
  detectImage,
  detectBatch,
  detectVideo,
  detectAudio,
  detectDeepfake,
  detectText,
  getTask,
  listTasks,
  getReport,
  getStats,
  login,
  createKey,
  listKeys,
  getCapabilities,
};

export default api;
