import { Pill } from '../../../design/ui';
import type { ApiKeyRow } from '../../../entities/key/types.gen';

const cellLine = { borderColor: 'var(--dg-desk-line)' } as const;

interface ProfileCardProps {
  hasToken: boolean;
  hasApiKey: boolean;
  keys: ApiKeyRow[] | null;
  keysError: string;
}

export default function ProfileCard({ hasToken, hasApiKey, keys, keysError }: ProfileCardProps) {
  const rows: Array<[string, string, string]> = [
    ['会话令牌', 'sessionStorage · dg_token', hasToken ? '已签发' : '未签发'],
    ['API 密钥', 'sessionStorage · dg_api_key', hasApiKey ? '已注入' : '未注入'],
    ['认证方式', 'Authorization: Bearer', '每次请求携带'],
    ['可用密钥', keysError ? '读取失败' : keys === null ? '读取中…' : keys.length + ' 把', 'GET /v1/keys'],
  ];

  return (
    <section className="dg-card">
      <div className="flex items-start justify-between border-b px-6 py-4" style={cellLine}>
        <div>
          <div className="dg-label">账户 · ACCOUNT</div>
          <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>会话身份</h2>
        </div>
        <Pill tone={hasToken ? 'clear' : 'muted'}>{hasToken ? '已登录' : '未登录'}</Pill>
      </div>

      <dl>
        {rows.map(([label, value, note]) => (
          <div
            key={label}
            className="grid grid-cols-[88px_minmax(0,1fr)_auto] items-baseline gap-4 border-b px-6 py-3 last:border-b-0"
            style={cellLine}
          >
            <dt className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
            <dd className="dg-num truncate text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{value}</dd>
            <dd className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{note}</dd>
          </div>
        ))}
      </dl>

      <p
        className="border-t px-6 py-4 text-[12px] leading-relaxed"
        style={{ ...cellLine, color: 'var(--dg-desk-text-2)' }}
      >
        姓名、联系方式、注册时间与最后登录由网关侧维护。本页未接账户资料接口，因此不展示、也不推测这些字段。
      </p>
    </section>
  );
}
