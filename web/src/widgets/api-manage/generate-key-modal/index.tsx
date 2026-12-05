import type { ApiKeyCreated } from '../../../entities/key/types';
import { ROLE_LABEL, cellLine } from '../shared';

interface Props {
  createdKey: ApiKeyCreated | null;
  keyRole: string;
  keyQuota: string;
  creating: boolean;
  copiedSecret: boolean;
  onRoleChange: (value: string) => void;
  onQuotaChange: (value: string) => void;
  onGenerate: () => void;
  onCopy: () => void;
  onClose: () => void;
}

export default function ApiManageGenerateKeyModal({
  createdKey,
  keyRole,
  keyQuota,
  creating,
  copiedSecret,
  onRoleChange,
  onQuotaChange,
  onGenerate,
  onCopy,
  onClose,
}: Props) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0"
        style={{ background: 'rgba(6, 10, 14, 0.62)' }}
        onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      />
      <div
        className="relative w-[440px] max-w-full border"
        style={{ borderColor: 'var(--dg-desk-line)', background: 'var(--dg-desk-2)', borderRadius: 'var(--dg-r)' }}
      >
        <div className="flex items-center justify-between border-b px-6 py-4" style={cellLine}>
          <div>
            <div className="dg-label">新增 · CREATE</div>
            <h3 className="mt-1 text-[14px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>
              {createdKey ? '密钥已签发' : '生成新 API 密钥'}
            </h3>
          </div>
          <button type="button" onClick={onClose} className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            关闭
          </button>
        </div>

        {createdKey ? (
          <div className="px-6 py-5">
            <p className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              明文只返回这一次，关闭后无法再次查看。请立即复制保存。
            </p>
            <div className="mt-3 border p-3" style={{ borderColor: 'var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}>
              <code className="dg-num break-all text-[12px] leading-relaxed" style={{ color: 'var(--dg-desk-text)' }}>
                {createdKey.api_key}
              </code>
            </div>
            <div className="mt-3 flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[11px]">
              <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>ID {createdKey.api_key_id}</span>
              <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>角色 {ROLE_LABEL[createdKey.role] ?? createdKey.role}</span>
              <span className="dg-num" style={{ color: 'var(--dg-desk-text-2)' }}>月额度 {createdKey.quota_month.toLocaleString()}</span>
            </div>
            <p className="mt-3 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>{createdKey.notice}</p>
            <div className="mt-5 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={onCopy}
                className="h-8 px-3 text-[12px]"
                style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
              >
                {copiedSecret ? '已复制' : '复制密钥'}
              </button>
              <button
                type="button"
                onClick={onClose}
                className="h-8 px-3 text-[12px]"
                style={{ background: 'var(--dg-c-fff)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk)' }}
              >
                完成
              </button>
            </div>
          </div>
        ) : (
          <div className="px-6 py-5">
            <label htmlFor="key-role" className="dg-label">角色</label>
            <select
              id="key-role"
              value={keyRole}
              onChange={(e) => onRoleChange(e.target.value)}
              className="mt-1.5 h-9 w-full bg-transparent px-2 text-[12.5px] outline-none"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
            >
              <option value="viewer" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>viewer · 只读</option>
              <option value="editor" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>editor · 可检测</option>
              <option value="admin" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>admin · 管密钥与统计</option>
            </select>

            <label htmlFor="key-quota" className="dg-label mt-4 block">月调用额度</label>
            <select
              id="key-quota"
              value={keyQuota}
              onChange={(e) => onQuotaChange(e.target.value)}
              className="mt-1.5 h-9 w-full bg-transparent px-2 text-[12.5px] outline-none"
              style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text)' }}
            >
              <option value="10000" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>1 万次 / 月</option>
              <option value="50000" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>5 万次 / 月</option>
              <option value="100000" style={{ color: 'var(--dg-ink)', background: 'var(--dg-surface)' }}>10 万次 / 月</option>
            </select>

            <p className="mt-4 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              提交 POST /v1/keys；密钥明文仅在响应中出现一次，服务端只存 sha256，本页之后只展示前缀。
            </p>

            <div className="mt-5 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={onClose}
                className="h-8 px-3 text-[12px]"
                style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
              >
                取消
              </button>
              <button
                type="button"
                onClick={onGenerate}
                disabled={creating}
                className="h-8 px-3 text-[12px] disabled:opacity-40"
                style={{ background: 'var(--dg-c-fff)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk)' }}
              >
                {creating ? '生成中…' : '生成密钥'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
