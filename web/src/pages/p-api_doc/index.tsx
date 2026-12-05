import { useEffect, useState } from 'react';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Section, SectionHead } from '../../design/ui';
import { API_BASE } from '../../services/api';
import { API_DETAILS } from '../../widgets/api-doc/api-data';
import ApiDetailPanel from '../../widgets/api-doc/api-detail-panel';
import DocHeader from '../../widgets/api-doc/doc-header';
import DocMobileNav from '../../widgets/api-doc/doc-mobile-nav';
import DocSidebar from '../../widgets/api-doc/doc-sidebar';
import RightRail from '../../widgets/api-doc/right-rail';
import { cellLine } from '../../widgets/api-doc/styles';
import type { ApiDetail } from '../../widgets/api-doc/types';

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

export default function ApiDocPage() {
  const [activeApiId, setActiveApiId] = useState('image-detect');
  const [exampleIndex, setExampleIndex] = useState(0);
  const [copiedKey, setCopiedKey] = useState('');

  useEffect(() => {
    const originalTitle = document.title;
    document.title = 'API 文档 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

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

  const activeApi = API_DETAILS.find((api) => api.id === activeApiId) ?? API_DETAILS[0];
  const examples: NonNullable<ApiDetail['codeExamples']> =
    activeApi.codeExamples && activeApi.codeExamples.length > 0
      ? activeApi.codeExamples
      : [{ language: 'HTTP', code: buildHttpExample(activeApi) }];
  const safeExampleIndex = Math.min(exampleIndex, examples.length - 1);
  const currentExample = examples[safeExampleIndex];
  const baseLabel = API_BASE === '' ? '/v1（same-origin 相对路径）' : API_BASE;
  const exampleKey = activeApi.id + '-' + safeExampleIndex;

  const rightRail = (
    <RightRail
      examples={examples}
      currentExample={currentExample}
      safeExampleIndex={safeExampleIndex}
      copiedKey={copiedKey}
      exampleKey={exampleKey}
      onCopy={handleCopyCode}
      onSelectExample={setExampleIndex}
    />
  );

  return (
    <PublicShell>
      <DocHeader baseLabel={baseLabel} />

      {/* 三栏文档 */}
      <div className="dg-wrap py-12">
        {/* 窄屏：接口横向导航 */}
        <DocMobileNav apiDetails={API_DETAILS} activeApiId={activeApiId} onSelect={handleApiSelection} />

        <div className="grid gap-8 lg:grid-cols-[184px_minmax(0,1fr)] xl:grid-cols-[184px_minmax(0,1fr)_300px]">
          {/* 左：接口导航 */}
          <DocSidebar apiDetails={API_DETAILS} activeApiId={activeApiId} onSelect={handleApiSelection} />

          {/* 中：正文 */}
          <div className="min-w-0">
            <ApiDetailPanel api={activeApi} copiedKey={copiedKey} onCopy={handleCopyCode} />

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