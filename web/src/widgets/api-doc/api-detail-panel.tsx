import { Pill } from '../../design/ui';
import { cellLine, deskLine } from './styles';
import type { ApiDetail } from './types';

interface Props {
  api: ApiDetail;
  copiedKey: string;
  onCopy: (text: string, key: string) => void;
}

export default function ApiDetailPanel({ api, copiedKey, onCopy }: Props) {
  return (
    <>
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="dg-h2 text-[26px] leading-tight">{api.title}</h2>
        {api.statusBadge ? <Pill tone="muted">{api.statusBadge}</Pill> : null}
      </div>
      <p className="dg-body mt-2 max-w-[720px]">{api.description}</p>

      {/* 方法与路径 */}
      <div className="mt-6 border" style={deskLine}>
        <div className="flex items-center gap-3 px-4 py-3">
          <span
            className="dg-num inline-flex h-6 shrink-0 items-center px-2 text-[11px]"
            style={{ border: '1px solid var(--dg-line-2)', borderRadius: 'var(--dg-r)', color: 'var(--dg-ink)' }}
          >
            {api.method}
          </span>
          <code className="dg-num min-w-0 flex-1 truncate text-[12px]" style={{ color: 'var(--dg-ink)' }} title={api.url}>
            {api.url}
          </code>
          <button
            type="button"
            onClick={() => onCopy(api.url, 'url')}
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
              {api.requestParams.map((param) => (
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
        {api.responseFields ? (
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
                {api.responseFields.map((field) => (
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

      {api.statusBadge ? (
        <div className="mt-6 border-l-2 px-4 py-2" style={{ borderColor: 'var(--dg-line-2)' }}>
          <p className="text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>
            未实现 · 501：请求返回 code=501、message=not_implemented，details 注明 feature 与原因；
            页面按契约展示，不提供可用性承诺。
          </p>
        </div>
      ) : null}
    </>
  );
}