import { useEffect, useState } from 'react';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Pill, Section, SectionHead } from '../../design/ui';
import { API_BASE } from '../../services/api';

interface ApiDetail {
  id: string;
  title: string;
  description: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  url: string;
  /** 未实现能力标注（后端 501 not_implemented） */
  statusBadge?: string;
  requestParams: Array<{
    name: string;
    type: string;
    required: boolean;
    description: string;
  }>;
  responseFields?: Array<{
    name: string;
    type: string;
    description: string;
  }>;
  codeExamples?: Array<{
    language: string;
    code: string;
  }>;
}

const NAV_GROUPS: Array<{ label: string; ids: string[] }> = [
  { label: '检测 / DETECT', ids: ['image-detect', 'audio-detect', 'video-detect', 'text-detect', 'deepfake-detect'] },
  { label: '批量与报告', ids: ['batch-detect', 'report-get'] },
  { label: '未实现', ids: ['custom-algorithm'] },
];

const ERRORS: Array<[string, string, string]> = [
  ['400', 'invalid_request', '缺字段 / 参数非法 / 路径穿越'],
  ['401', 'unauthorized', '无密钥、密钥错误、JWT 无效或过期'],
  ['403', 'forbidden', '角色越权、访问他人任务或报告'],
  ['404', 'not_found', '任务 / 报告 / 密钥 / 路径不存在'],
  ['413', 'image_too_large', '图片超过 10 MB 或尺寸上限'],
  ['413', 'payload_too_large', '请求体超过 500 MB'],
  ['415', 'unsupported_media', '扩展名或媒体类型不支持'],
  ['422', 'invalid_image', '图像解码失败'],
  ['422', 'batch_too_large', '批量超过 50 个文件'],
  ['429', 'quota_exceeded', '月度配额用尽（附 Retry-After）'],
  ['429', 'rate_limited', '每分钟超过限流'],
  ['500', 'internal_error', '未捕获异常'],
  ['501', 'not_implemented', '自定义算法上传；报告 PDF 导出'],
  ['503', 'detector_unavailable', '深度与传统两路均不可用；/readyz 未就绪同样 503'],
  ['400', 'path_traversal', '文件名含 .. 或路径分隔符'],
];

function buildHttpExample(api: ApiDetail): string {
  const lines: string[] = [`${api.method} ${api.url}`, 'X-Api-Key: <dgk_…>'];
  const bodyParams = api.requestParams.filter((p) => p.name !== 'api_key');
  if (api.method !== 'GET' && bodyParams.length > 0) {
    lines.push('', '# 请求体 / 表单字段');
    bodyParams.forEach((p) => {
      lines.push(`#   ${p.name}  ${p.type}${p.required ? '（必填）' : ''}`);
    });
  }
  lines.push('', '# 响应：统一包裹');
  lines.push('{"code":0,"message":"ok","request_id":"…","data":{…}}');
  return lines.join('\n');
}

const cellLine = { borderColor: 'var(--dg-line)' } as const;
const deskLine = { borderColor: 'var(--dg-line-2)' } as const;

export default function ApiDocPage() {
  const [activeApiId, setActiveApiId] = useState('image-detect');
  const [exampleIndex, setExampleIndex] = useState(0);
  const [copiedKey, setCopiedKey] = useState('');

  useEffect(() => {
    const originalTitle = document.title;
    document.title = 'API 文档 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const apiDetails: ApiDetail[] = [
    {
      id: 'image-detect',
      title: '图片检测 API',
      description: '检测图片是否为 AI 生成、PS 篡改或合成内容；单请求返回判定、置信度、证据与依据。',
      method: 'POST',
      url: `${API_BASE}/v1/detect/image`,
      requestParams: [
        { name: 'file', type: 'file', required: true, description: '待检测图片（multipart 字段名 file），支持 JPG/PNG/WEBP，最大 10MB' },
        { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket，默认 free' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单' },
        { name: 'detect_types', type: 'array', required: false, description: '检测类型，可选值：ai_generated, photoshop, splicing' },
      ],
      responseFields: [
        { name: 'task_id', type: 'string', description: '检测任务 ID（已落库）' },
        { name: 'result', type: 'string', description: '检测结果：real / fake / suspicious' },
        { name: 'confidence', type: 'number', description: '置信度，0–100' },
        { name: 'analysis', type: 'object', description: '详细分析结果' },
      ],
      codeExamples: [
        {
          language: 'Python',
          code: `import requests

url = "${API_BASE}/v1/detect/image"
api_key = "your_api_key_here"
image_path = "test_image.jpg"

files = {"file": open(image_path, "rb")}
headers = {"X-Api-Key": api_key}

response = requests.post(url, files=files, headers=headers)
result = response.json()

print(result)`,
        },
        {
          language: 'JavaScript',
          code: `const axios = require('axios');
const FormData = require('form-data');
const fs = require('fs');

const url = '${API_BASE}/v1/detect/image';
const apiKey = 'your_api_key_here';
const imagePath = 'test_image.jpg';

const form = new FormData();
form.append('file', fs.createReadStream(imagePath));

axios.post(url, form, {
  headers: { ...form.getHeaders(), 'X-Api-Key': apiKey }
})
.then(response => {
  console.log(response.data);
})
.catch(error => {
  console.error(error);
});`,
        },
      ],
    },
    {
      id: 'audio-detect',
      title: '音频检测 API',
      description: '检测 WAV 中的复制段与拼接突变（基线规则，阈值未校准）；仅接受 WAV PCM。',
      method: 'POST',
      url: `${API_BASE}/v1/detect/audio`,
      requestParams: [
        { name: 'file', type: 'file', required: true, description: '待检测音频（multipart 字段名 file）；仅 WAV PCM，最大 50MB（无 ffmpeg，MP3 请先转 WAV）' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单' },
      ],
    },
    {
      id: 'video-detect',
      title: '视频检测 API',
      description: '按 1fps 最多抽 6 帧复用图像通道（基线，抽样参数未标定）。',
      method: 'POST',
      url: `${API_BASE}/v1/detect/video`,
      requestParams: [
        { name: 'file', type: 'file', required: true, description: '待检测视频（multipart 字段名 file），MP4/AVI/MOV 等，最大 200MB' },
        { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单' },
      ],
    },
    {
      id: 'text-detect',
      title: '文本检测 API',
      description: '检测复制粘贴型重复段落（字符 n-gram；基线，阈值未校准）。',
      method: 'POST',
      url: `${API_BASE}/v1/detect/text`,
      requestParams: [
        { name: 'text', type: 'string', required: true, description: '待检测文本内容（JSON body），最大 10000 字符，超限返回 400' },
        { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
      ],
    },
    {
      id: 'deepfake-detect',
      title: '深度伪造检测 API',
      description: '肤色人脸候选 + 高通残差 / 块效应 / 色度高频取证（基线启发式，不是 deepfake 模型）。',
      method: 'POST',
      url: `${API_BASE}/v1/detect/deepfake`,
      requestParams: [
        { name: 'file', type: 'file', required: true, description: '含人脸的图片（multipart 字段名 file），最大 10MB；未检出人脸时返回 undetermined' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
      ],
      responseFields: [
        { name: 'task_id', type: 'string', description: '检测任务 ID（已落库）' },
        { name: 'verdict', type: 'string', description: 'real / fake / suspicious / undetermined' },
        { name: 'report_id', type: 'string', description: '报告 ID（GET /v1/report/{id}）' },
        { name: 'evidence.boxes', type: 'array', description: '人脸候选框（归一化 0–1）' },
      ],
    },
    {
      id: 'batch-detect',
      title: '批量检测 API',
      description: '批量提交多个文件，返回 202 与 batch_id / task_ids；单次最多 50 个文件。',
      method: 'POST',
      url: `${API_BASE}/v1/detect/batch`,
      requestParams: [
        { name: 'files', type: 'array', required: true, description: '待检测文件数组（multipart 字段名 files，可重复追加），支持混合类型，单次最多 50 个' },
        { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket' },
        { name: 'callback_url', type: 'string', required: false, description: '检测完成后的回调地址' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
      ],
      responseFields: [
        { name: 'batch_id', type: 'string', description: '批次号' },
        { name: 'task_ids', type: 'array', description: '该批次下的任务 ID 列表' },
        { name: 'count', type: 'number', description: '本批文件数' },
        { name: 'items', type: 'array', description: '逐文件 task_id / filename / file_bytes / sha256' },
      ],
    },
    {
      id: 'report-get',
      title: '报告获取 API',
      description: '获取检测报告与存证链；JSON 与 HTML 已实现，PDF 导出未实现。',
      method: 'GET',
      url: `${API_BASE}/v1/report/{report_id}`,
      requestParams: [
        { name: 'report_id', type: 'string', required: true, description: '报告 ID，在 URL 路径中（GET /v1/report/{report_id}）' },
        { name: 'format', type: 'string', required: false, description: '报告格式：json（默认）/ html；pdf 返回 501' },
        { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
      ],
      responseFields: [
        { name: 'report_id', type: 'string', description: '报告 ID' },
        { name: 'verdict', type: 'string', description: 'real / fake / suspicious / undetermined' },
        { name: 'confidence', type: 'number', description: '置信度' },
        { name: 'report_sha256', type: 'string', description: '报告哈希' },
        { name: 'chain_json', type: 'array', description: '存证链步骤（时间 / 哈希 / 版本 / 设备）' },
        { name: 'report', type: 'object', description: '检测 data 段（metrics / evidence / rationale）' },
      ],
    },
    {
      id: 'custom-algorithm',
      title: '自定义算法 API',
      description: '未实现 · 501：后端返回 not_implemented。首版仅支持平台内置算法，不接收 .py 上传。',
      method: 'POST',
      url: `${API_BASE}/v1/algorithm/custom`,
      statusBadge: '未实现 · 501',
      requestParams: [
        { name: '（无）', type: '-', required: false, description: '首版不接收算法文件上传；任意代码执行能力不在承诺范围内' },
      ],
      responseFields: [
        { name: 'code', type: 'number', description: '501' },
        { name: 'message', type: 'string', description: 'not_implemented' },
        { name: 'data', type: 'null', description: '无算法注册结果' },
      ],
      codeExamples: [
        {
          language: 'HTTP',
          code: `POST ${API_BASE}/v1/algorithm/custom
Authorization: Bearer <JWT>

# 响应（HTTP 501）
{"code":501,"message":"not_implemented","request_id":"...","data":null,
 "details":{"feature":"algorithm/custom","note":"首版仅支持平台内置算法"}}`,
        },
      ],
    },
  ];

  const handleApiSelection = (apiId: string) => {
    setActiveApiId(apiId);
    setExampleIndex(0);
  };

  const handleCopyCode = async (text: string, key: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey((current) => (current === key ? '' : current)), 2000);
    } catch (err) {
      console.error('复制失败:', err);
    }
  };

  const activeApi = apiDetails.find((api) => api.id === activeApiId) ?? apiDetails[0];
  const examples: NonNullable<ApiDetail['codeExamples']> =
    activeApi.codeExamples && activeApi.codeExamples.length > 0
      ? activeApi.codeExamples
      : [{ language: 'HTTP', code: buildHttpExample(activeApi) }];
  const safeExampleIndex = Math.min(exampleIndex, examples.length - 1);
  const currentExample = examples[safeExampleIndex];
  const baseLabel = API_BASE === '' ? '/v1（same-origin 相对路径）' : API_BASE;
  const exampleKey = activeApi.id + '-' + safeExampleIndex;

  const headerFacts: Array<[string, string]> = [
    ['基地址', baseLabel],
    ['鉴权', 'X-Api-Key: dgk_… 或 Authorization: Bearer'],
    ['响应包裹', '{code, message, request_id, data}'],
    ['版本', 'v1 · 失败 code = HTTP 状态'],
  ];

  /* 右栏：示例代码 + 鉴权与限制；xl 以下随正文下沉，避免窄屏三栏 */
  const rightRail = (
    <div className="space-y-6">
      <div className="border" style={cellLine}>
        <div className="flex items-center justify-between border-b px-4 py-3" style={cellLine}>
          <span className="dg-label">示例代码 · {currentExample.language}</span>
          <button
            type="button"
            onClick={() => handleCopyCode(currentExample.code, exampleKey)}
            className="h-6 px-2 text-[11px]"
            style={{ border: '1px solid var(--dg-line-2)', borderRadius: 'var(--dg-r)', color: 'var(--dg-ink-2)' }}
          >
            {copiedKey === exampleKey ? '已复制' : '复制'}
          </button>
        </div>
        {examples.length > 1 ? (
          <div className="flex flex-wrap gap-1.5 border-b px-4 py-2.5" style={cellLine}>
            {examples.map((ex, index) => (
              <button
                key={ex.language}
                type="button"
                onClick={() => setExampleIndex(index)}
                className="h-6 px-2.5 text-[11px]"
                style={{
                  border: '1px solid ' + (index === safeExampleIndex ? 'var(--dg-ink)' : 'var(--dg-line)'),
                  borderRadius: 'var(--dg-r)',
                  background: index === safeExampleIndex ? 'var(--dg-ink)' : 'transparent',
                  color: index === safeExampleIndex ? '#fff' : 'var(--dg-ink-2)',
                }}
              >
                {ex.language}
              </button>
            ))}
          </div>
        ) : null}
        <pre
          className="dg-num max-h-[380px] overflow-auto px-4 py-3 text-[11.5px] leading-[1.7]"
          style={{ color: 'var(--dg-ink-2)' }}
        >
          <code>{currentExample.code}</code>
        </pre>
        <div className="border-t px-4 py-2.5" style={cellLine}>
          <p className="dg-num text-[10px]" style={{ color: 'var(--dg-ink-3)' }}>
            API_BASE = VITE_API_BASE_URL；构建为 same-origin 时走 /v1 相对路径
          </p>
        </div>
      </div>

      <div className="border p-4" style={cellLine}>
        <div className="dg-label">鉴权与限制</div>
        <dl className="mt-3">
          {[
            ['鉴权头', 'X-Api-Key: dgk_<32 hex>；或 Authorization: Bearer <JWT>（8h）'],
            ['限流', '每密钥默认 60 次/分（可配）；超限 429 rate_limited'],
            ['配额', '密钥字段 quota_month；用尽 429 quota_exceeded + Retry-After'],
            ['上限', '图片 10MB · 音频 50MB · 视频 200MB · 批量 50 个'],
            ['未实现', '自定义算法 501 · 报告 PDF 501'],
          ].map(([k, v]) => (
            <div key={k} className="flex gap-3 border-t py-2 first:border-t-0" style={cellLine}>
              <dt className="w-[52px] shrink-0 text-[11.5px]" style={{ color: 'var(--dg-ink-3)' }}>{k}</dt>
              <dd className="text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>{v}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );

  return (
    <PublicShell>
      {/* 文档头 */}
      <section className="border-b" style={cellLine}>
        <div className="dg-wrap py-14">
          <p className="dg-label">API 文档 / API DOCS · v1</p>
          <h1 className="dg-display mt-5 text-[42px] leading-[1.12]" style={{ maxWidth: 820 }}>
            五模态接口，
            <br />
            <em>一套判定契约</em>
          </h1>
          <p className="dg-lede mt-6 max-w-[680px]">
            已实装五个模态：图像、视频、音频、文本、深度伪造。图像之外的四个模态为基线算法、阈值未校准
            （calibrated=false），接口可用但不承诺准确率；自定义算法与报告 PDF 导出未实现，返回 501。
          </p>

          <div className="mt-10 grid grid-cols-1 gap-px border-y sm:grid-cols-2 lg:grid-cols-4" style={{ background: 'var(--dg-line)' }}>
            {headerFacts.map(([k, v]) => (
              <div key={k} className="px-5 py-4" style={{ background: 'var(--dg-paper)' }}>
                <div className="dg-label">{k}</div>
                <div className="dg-num mt-1.5 break-all text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-ink)' }}>{v}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 三栏文档 */}
      <div className="dg-wrap py-12">
        {/* 窄屏：接口横向导航 */}
        <div className="mb-6 flex gap-1.5 overflow-x-auto pb-2 lg:hidden">
          {apiDetails.map((api) => {
            const on = api.id === activeApiId;
            return (
              <button
                key={api.id}
                type="button"
                onClick={() => handleApiSelection(api.id)}
                className="shrink-0 whitespace-nowrap px-3 py-1.5 text-[12px]"
                style={{
                  border: '1px solid ' + (on ? 'var(--dg-ink)' : 'var(--dg-line)'),
                  borderRadius: 'var(--dg-r)',
                  background: on ? 'var(--dg-ink)' : 'transparent',
                  color: on ? '#fff' : 'var(--dg-ink-2)',
                }}
              >
                {api.title}
              </button>
            );
          })}
        </div>

        <div className="grid gap-8 lg:grid-cols-[184px_minmax(0,1fr)] xl:grid-cols-[184px_minmax(0,1fr)_300px]">
          {/* 左：接口导航 */}
          <aside className="hidden self-start lg:sticky lg:block" style={{ top: 'calc(var(--dg-nav-h) + 28px)' }}>
            <div className="border-l" style={{ borderColor: 'var(--dg-line)' }}>
              {NAV_GROUPS.map((group) => (
                <div key={group.label} className="mb-5">
                  <div className="dg-label mb-2 pl-3">{group.label}</div>
                  {group.ids.map((id) => {
                    const api = apiDetails.find((item) => item.id === id);
                    if (!api) return null;
                    const on = api.id === activeApiId;
                    return (
                      <button
                        key={api.id}
                        type="button"
                        aria-current={on ? 'true' : undefined}
                        onClick={() => handleApiSelection(api.id)}
                        className="-ml-px flex w-full items-baseline justify-between gap-2 border-l-2 py-1.5 pl-3 pr-2 text-left text-[12.5px]"
                        style={{
                          borderColor: on ? 'var(--dg-ink)' : 'transparent',
                          color: on ? 'var(--dg-ink)' : 'var(--dg-ink-2)',
                          fontWeight: on ? 600 : 400,
                        }}
                      >
                        <span>{api.title}</span>
                        {api.statusBadge ? (
                          <span className="dg-num text-[9.5px]" style={{ color: 'var(--dg-ink-3)' }}>501</span>
                        ) : null}
                      </button>
                    );
                  })}
                </div>
              ))}
            </div>
            <div className="mt-6 border-t pt-4" style={cellLine}>
              <Btn to="/api-manage" variant="ghost" size="sm">签发密钥</Btn>
            </div>
          </aside>

          {/* 中：正文 */}
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline justify-between gap-3">
              <h2 className="dg-h2 text-[26px] leading-tight">{activeApi.title}</h2>
              {activeApi.statusBadge ? <Pill tone="muted">{activeApi.statusBadge}</Pill> : null}
            </div>
            <p className="dg-body mt-2 max-w-[720px]">{activeApi.description}</p>

            {/* 方法与路径 */}
            <div className="mt-6 border" style={deskLine}>
              <div className="flex items-center gap-3 px-4 py-3">
                <span
                  className="dg-num inline-flex h-6 shrink-0 items-center px-2 text-[11px]"
                  style={{ border: '1px solid var(--dg-line-2)', borderRadius: 'var(--dg-r)', color: 'var(--dg-ink)' }}
                >
                  {activeApi.method}
                </span>
                <code className="dg-num min-w-0 flex-1 truncate text-[12px]" style={{ color: 'var(--dg-ink)' }} title={activeApi.url}>
                  {activeApi.url}
                </code>
                <button
                  type="button"
                  onClick={() => handleCopyCode(activeApi.url, 'url')}
                  className="h-6 shrink-0 px-2 text-[11px]"
                  style={{ border: '1px solid var(--dg-line-2)', borderRadius: 'var(--dg-r)', color: 'var(--dg-ink-2)' }}
                >
                  {copiedKey === 'url' ? '已复制' : '复制地址'}
                </button>
              </div>
            </div>

            {/* 请求参数 */}
            <section className="mt-8">
              <div className="dg-label mb-2.5">请求参数 · REQUEST</div>
              <div className="overflow-x-auto border" style={cellLine}>
                <table className="dg-table">
                  <thead>
                    <tr>
                      <th>参数名</th>
                      <th>类型</th>
                      <th>必填</th>
                      <th>说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activeApi.requestParams.map((param) => (
                      <tr key={param.name + param.type}>
                        <td className="dg-num whitespace-nowrap text-[12px]">{param.name}</td>
                        <td className="dg-num whitespace-nowrap text-[11.5px]" style={{ color: 'var(--dg-ink-3)' }}>{param.type}</td>
                        <td className="whitespace-nowrap text-[12px]" style={{ color: param.required ? 'var(--dg-ink)' : 'var(--dg-ink-3)' }}>
                          {param.required ? '是' : '否'}
                        </td>
                        <td style={{ color: 'var(--dg-ink-2)' }}>{param.description}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* 响应字段 */}
            <section className="mt-8">
              <div className="dg-label mb-2.5">响应字段 · RESPONSE</div>
              {activeApi.responseFields ? (
                <div className="overflow-x-auto border" style={cellLine}>
                  <table className="dg-table">
                    <thead>
                      <tr>
                        <th>字段</th>
                        <th>类型</th>
                        <th>说明</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeApi.responseFields.map((field) => (
                        <tr key={field.name}>
                          <td className="dg-num whitespace-nowrap text-[12px]">{field.name}</td>
                          <td className="dg-num whitespace-nowrap text-[11.5px]" style={{ color: 'var(--dg-ink-3)' }}>{field.type}</td>
                          <td style={{ color: 'var(--dg-ink-2)' }}>{field.description}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="border-l-2 px-4 py-2" style={{ borderColor: 'var(--dg-line-2)' }}>
                  <p className="text-[12.5px]" style={{ color: 'var(--dg-ink-2)' }}>
                    本接口沿用统一包裹，data 段与图像检测同构（task_id / verdict / confidence / metrics / evidence / rationale）；
                    逐字段定义见下方统一响应与「报告获取 API」。
                  </p>
                </div>
              )}
            </section>

            {activeApi.statusBadge ? (
              <div className="mt-6 border-l-2 px-4 py-2" style={{ borderColor: 'var(--dg-line-2)' }}>
                <p className="text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>
                  未实现 · 501：请求返回 code=501、message=not_implemented，details 注明 feature 与原因；
                  页面按契约展示，不提供可用性承诺。
                </p>
              </div>
            ) : null}

            {/* 窄屏：示例下沉 */}
            <div className="mt-8 xl:hidden">{rightRail}</div>
          </div>

          {/* 右：示例代码 */}
          <aside className="hidden self-start xl:block">{rightRail}</aside>
        </div>
      </div>

      {/* 统一响应与错误码 */}
      <Section tone="surface">
        <SectionHead
          index="契约 / CONTRACT"
          title="统一包裹 + 十五个错误码"
          lead="成功与失败共用同一包裹；code 为 0 表示成功，失败时 code 等于 HTTP 状态，message 取固定的符号名。"
        />
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <div className="space-y-4">
            {[
              ['成功', '{"code":0,"message":"ok","request_id":"9f1c…","data":{ … }}'],
              ['失败', '{"code":413,"message":"image_too_large","request_id":"9f1c…",\n "data":null,"details":{"limit_bytes":10485760}}'],
            ].map(([label, code]) => (
              <div key={label} className="border" style={cellLine}>
                <div className="border-b px-4 py-2.5" style={cellLine}>
                  <span className="dg-label">{label} · HTTP 包裹</span>
                </div>
                <pre className="dg-num overflow-x-auto px-4 py-3 text-[11.5px] leading-[1.7]" style={{ color: 'var(--dg-ink-2)' }}>
                  <code>{code}</code>
                </pre>
              </div>
            ))}
            <p className="dg-small">
              每个请求与响应都带 X-Request-Id；排障时以 request_id 对齐网关与推理日志，不靠时间戳猜测。
            </p>
          </div>

          <div className="overflow-x-auto border" style={cellLine}>
            <table className="dg-table">
              <thead>
                <tr>
                  <th>HTTP</th>
                  <th>message</th>
                  <th>触发</th>
                </tr>
              </thead>
              <tbody>
                {ERRORS.map(([http, message, trigger]) => (
                  <tr key={message}>
                    <td className="dg-num whitespace-nowrap text-[12px]">{http}</td>
                    <td className="dg-num whitespace-nowrap text-[12px]">{message}</td>
                    <td style={{ color: 'var(--dg-ink-2)' }}>{trigger}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </Section>

      {/* 常见问题 */}
      <Section>
        <SectionHead
          index="接入 / FAQ"
          title="集成时最常问的四件事"
          lead="答案与代码同源：不写文档里不存在的能力，未实现的部分直接标 501。"
        />
        <div className="grid gap-px md:grid-cols-2" style={{ background: 'var(--dg-line)' }}>
          {[
            ['如何获取密钥？', '登录后在 API 管理页签发（POST /v1/keys，admin 角色）。默认额度 quota_month=10000；密钥明文仅创建时返回一次，服务端只存 sha256。'],
            ['调用有什么限制？', '配额由密钥的 quota_month 决定，用尽返回 429 quota_exceeded；每密钥默认 60 次/分，超限 429 rate_limited。文件大小上限以接口返回为准（413 / 422）。'],
            ['调用失败怎么排查？', '先看包裹里的 code 与 message（见上表），再用 request_id 对齐服务端日志；401 是身份问题，403 是角色或归属问题，422 是材料本身无法解码。'],
            ['调用量与日志在哪看？', 'API 管理页读取 GET /v1/stats?range=30d 与 GET /v1/logs（admin）；统计只含 status=done / failed 的完成样本。'],
          ].map(([q, a]) => (
            <div key={q} className="p-6" style={{ background: 'var(--dg-surface)' }}>
              <h3 className="text-[14px] font-medium">{q}</h3>
              <p className="dg-small mt-2 max-w-[520px]">{a}</p>
            </div>
          ))}
        </div>

        <div className="mt-8 border-t pt-6" style={cellLine}>
          <Honesty>
            视频 / 音频 / 文本 / 深度伪造为基线实现，阈值未完成生产标定（calibrated=false），跨模态精度不作承诺；
            自定义算法与报告 PDF 导出未实现 · 501。本页示例为接口契约示例，调用结果以实际响应为准。
          </Honesty>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
          <p className="dg-small">需要签发密钥或核对调用量，进入取证台的 API 管理页。</p>
          <Btn to="/api-manage">打开 API 管理</Btn>
        </div>
      </Section>
    </PublicShell>
  );
}
