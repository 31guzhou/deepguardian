import type { ApiKeyRow } from '../../../entities/key/types.gen';
import { ROLE_LABEL, cellLine, formatTime } from '../shared';

interface Props {
  activeKey: ApiKeyRow;
  onClose: () => void;
}

export default function ApiManageKeyDetailDrawer({ activeKey, onClose }: Props) {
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
            <div className="dg-label">密钥详情 · KEY</div>
            <h3 className="mt-1 text-[14px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>安全字段</h3>
          </div>
          <button type="button" onClick={onClose} className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            关闭
          </button>
        </div>
        <dl className="p-6">
          {[
            ['密钥 ID', activeKey.api_key_id],
            ['前缀', activeKey.key_prefix ? activeKey.key_prefix + '…' : '—'],
            ['角色', ROLE_LABEL[activeKey.role] ?? activeKey.role],
            ['月额度', typeof activeKey.quota_month === 'number' ? activeKey.quota_month.toLocaleString() : '—'],
            ['状态', activeKey.status === 'active' ? '启用' : '禁用'],
            ['创建时间', formatTime(activeKey.created_at)],
          ].map(([label, value]) => (
            <div key={label} className="grid grid-cols-[78px_minmax(0,1fr)] gap-3 border-t py-2.5 first:border-t-0" style={cellLine}>
              <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
              <dd className="dg-num break-all text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{value}</dd>
            </div>
          ))}
        </dl>
        <p className="border-t px-6 py-4 text-[11.5px] leading-relaxed" style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}>
          接口只返回安全字段（GET /v1/keys 白名单），不含 key_hash；明文密钥在创建时一次性返回，之后不可再取，页面因此不展示。
        </p>
      </aside>
    </div>
  );
}
