import type { AuditRow } from '../shared';
import { cellLine, formatTime } from '../shared';

interface Props {
  activeLog: AuditRow;
  onClose: () => void;
}

export default function ApiManageLogDetailDrawer({ activeLog, onClose }: Props) {
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="absolute inset-0"
        style={{ background: 'rgba(6, 10, 14, 0.55)' }}
        onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      />
      <aside
        className="relative h-full w-[380px] max-w-full overflow-y-auto border-l"
        style={{ borderColor: 'var(--dg-desk-line)', background: 'var(--dg-desk-2)' }}
      >
        <div className="flex items-center justify-between border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">日志详情 · AUDIT</div>
            <h3 className="mt-1 text-[14px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>请求记录</h3>
          </div>
          <button type="button" onClick={onClose} className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            关闭
          </button>
        </div>
        <dl className="p-6">
          {[
            ['调用时间', formatTime(activeLog.created_at)],
            ['方法', activeLog.method],
            ['路径', activeLog.path],
            ['密钥', activeLog.api_key_id ?? '—'],
            ['状态码', String(activeLog.status_code)],
            ['耗时', typeof activeLog.ms === 'number' ? String(activeLog.ms) + ' ms' : '—'],
            ['IP', activeLog.ip ?? '—'],
            ['请求号', activeLog.request_id ?? '—'],
            ['租户', activeLog.tenant_id ?? '—'],
          ].map(([label, value]) => (
            <div key={label} className="grid grid-cols-[78px_minmax(0,1fr)] gap-3 border-t py-2.5 first:border-t-0" style={cellLine}>
              <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
              <dd className="dg-num break-all text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{value}</dd>
            </div>
          ))}
        </dl>
        <p className="border-t px-6 py-4 text-[11.5px] leading-relaxed" style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}>
          日志字段以审计表行为准（method / path / status_code / ip / ms / request_id）；请求与响应正文不入审计表，因此不在本页展示。
        </p>
      </aside>
    </div>
  );
}