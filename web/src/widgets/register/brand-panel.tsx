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
  ['用户名', '3–20 个字符，中文 / 字母 / 数字 / 下划线'],
  ['口令', '8 位以上，含大写、小写字母与数字'],
  ['验证码', '6 位数字，60 秒内可重发'],
];

export default function RegisterBrandPanel() {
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

        <h1 className="dg-h2 mt-12 max-w-[420px]">建一个账号，把材料留在域内</h1>
        <p className="dg-body mt-5 max-w-[400px]">
          账号用于沉淀检测记录、报告与异议；材料只在本地下域网关内处理，不出域。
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
        本地化部署 · 材料不出域 · 账号资料由网关侧维护
      </p>
    </section>
  );
}