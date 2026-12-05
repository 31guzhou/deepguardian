import { Btn, Pill } from '../../../design/ui';
import type { ApiKeyRow } from '../../../entities/key/types.gen';
import { ROLE_LABEL, cellLine, formatTime } from '../shared';

const KEY_GRID = 'grid grid-cols-[minmax(190px,1.4fr)_104px_118px_88px_168px_150px] items-center gap-4';

interface Props {
  keys: ApiKeyRow[] | null;
  loading: boolean;
  error: string;
  keyBusy: string;
  onOpenGenerate: () => void;
  onOpenDetail: (key: ApiKeyRow) => void;
  onKeyAction: (action: 'active' | 'disabled' | 'delete', keyId: string) => void;
}

export default function ApiManageKeysTable({ keys, loading, error, keyBusy, onOpenGenerate, onOpenDetail, onKeyAction }: Props) {
  const quotaTotal = keys && keys.length > 0 ? keys.reduce((sum, key) => sum + (key.quota_month || 0), 0) : null;

  return (
    <section className="dg-card mt-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={cellLine}>
        <div>
          <div className="dg-label">密钥 · KEYS</div>
          <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>API 密钥</h2>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {keys ? '共 ' + String(keys.length) + ' 把' : '读取中…'}
            {quotaTotal === null ? '' : ' · 月额度合计 ' + quotaTotal.toLocaleString()}
          </span>
          <Btn onClick={onOpenGenerate} variant="invert" size="sm">生成新密钥</Btn>
        </div>
      </div>

      <div className="overflow-x-auto">
        <div className="min-w-[880px]">
          <div className={KEY_GRID + ' border-b px-6 py-2.5'} style={cellLine}>
            <span className="dg-label">密钥 ID / 前缀</span>
            <span className="dg-label">角色</span>
            <span className="dg-label">月额度</span>
            <span className="dg-label">状态</span>
            <span className="dg-label">创建时间</span>
            <span className="dg-label text-right">操作</span>
          </div>

          {loading ? (
            <p className="px-6 py-10 text-center text-[12.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              正在读取 GET /v1/keys…
            </p>
          ) : error ? (
            <div className="px-6 py-8">
              <p className="border-l-2 pl-3 text-[12.5px]" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
                {error}　·　该接口要求 admin 角色，请确认登录态
              </p>
            </div>
          ) : !keys || keys.length === 0 ? (
            <div className="px-6 py-10 text-center">
              <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>暂无 API 密钥</p>
              <p className="mt-1 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                GET /v1/keys 返回 0 条。签发后密钥只在这里展示前缀，明文仅在创建时返回一次。
              </p>
              <div className="mt-4 flex justify-center">
                <Btn onClick={onOpenGenerate} variant="outline-invert" size="sm">生成新密钥</Btn>
              </div>
            </div>
          ) : (
            keys.map((key) => (
              <div
                key={key.api_key_id}
                className={KEY_GRID + ' border-b px-6 py-3 text-[12.5px] last:border-b-0'}
                style={cellLine}
              >
                <div className="min-w-0">
                  <div className="dg-num truncate" title={key.api_key_id} style={{ color: 'var(--dg-desk-text)' }}>
                    {key.api_key_id}
                  </div>
                  <div className="dg-num mt-0.5 text-[10px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {key.key_prefix ? key.key_prefix + '…' : '—'}
                  </div>
                </div>
                <span style={{ color: 'var(--dg-desk-text)' }}>{ROLE_LABEL[key.role] ?? key.role}</span>
                <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {typeof key.quota_month === 'number' ? key.quota_month.toLocaleString() + ' /月' : '—'}
                </span>
                <span>
                  {key.status === 'active' ? <Pill tone="clear">启用</Pill> : <Pill tone="muted">禁用</Pill>}
                </span>
                <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>{formatTime(key.created_at)}</span>
                <span className="flex items-center justify-end gap-1.5">
                  <button
                    type="button"
                    onClick={() => onOpenDetail(key)}
                    className="h-6 px-2 text-[11px]"
                    style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                  >
                    详情
                  </button>
                  <button
                    type="button"
                    disabled={keyBusy === key.api_key_id}
                    onClick={() => onKeyAction(key.status === 'active' ? 'disabled' : 'active', key.api_key_id)}
                    className="h-6 px-2 text-[11px] disabled:opacity-40"
                    style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                  >
                    {key.status === 'active' ? '禁用' : '启用'}
                  </button>
                  <button
                    type="button"
                    disabled={keyBusy === key.api_key_id}
                    onClick={() => onKeyAction('delete', key.api_key_id)}
                    className="h-6 px-2 text-[11px] disabled:opacity-40"
                    style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
                  >
                    删除
                  </button>
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}
