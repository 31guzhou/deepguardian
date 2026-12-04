import { Link } from 'react-router-dom';

function Mark() {
  return (
    <svg width="30" height="30" viewBox="0 0 26 26" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      <path d="M1.5 6.5V1.5h5M24.5 6.5V1.5h-5M1.5 19.5v5h5M24.5 19.5v5h-5" />
      <circle cx="13" cy="13" r="5.6" />
      <circle cx="13" cy="13" r="1.9" fill="currentColor" stroke="none" />
    </svg>
  );
}

const RULES: Array<[string, string]> = [
  ['验证码', '6 位数字，60 秒内可重发'],
  ['新口令', '8–20 位，含字母与数字'],
  ['完成后', '自动返回登录，重新签发会话令牌'],
];

export default function ForgotPasswordBrandAside() {
  return (
    <section
      className="flex flex-col justify-between border-b py-12 lg:border-b-0 lg:border-r lg:py-16 lg:pr-16"
      style={{ borderColor: 'var(--dg-line)' }}
    >
      <div>
        <Link to="/home" className="inline-flex items-center gap-3" style={{ color: 'var(--dg-ink)' }}>
          <Mark />
          <span className="leading-none">
            <span className="block text-[16px] font-semibold tracking-[-0.02em]">DeepGuardian</span>
            <span className="dg-num mt-1.5 block text-[10.5px] tracking-[0.06em]" style={{ color: 'var(--dg-ink-3)' }}>
              数字材料鉴伪引擎
            </span>
          </span>
        </Link>

        <h1 className="dg-h2 mt-12 max-w-[420px]">换一把钥匙，记录还在</h1>
        <p className="dg-body mt-5 max-w-[400px]">
          用注册邮箱或手机号接收验证码，重置口令后回到登录；账号下的检测记录、报告与哈希不随口令变动。
        </p>

        <dl className="mt-10 max-w-[440px]">
          {RULES.map(([key, text]) => (
            <div
              key={key}
              className="grid grid-cols-[72px_minmax(0,1fr)] gap-4 border-t py-3"
              style={{ borderColor: 'var(--dg-line)' }}
            >
              <dt className="dg-label pt-[2px]">{key}</dt>
              <dd className="text-[13px] leading-relaxed" style={{ color: 'var(--dg-ink-2)' }}>{text}</dd>
            </div>
          ))}
        </dl>
      </div>

      <p className="dg-num mt-10 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
        本地化部署 · 材料不出域 · 阈值未完成生产标定
      </p>
    </section>
  );
}