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

const LOGIN_FACTS: Array<[string, string]> = [
  ['检测记录', 'GET /v1/tasks 返回的任务、类型与状态'],
  ['证据与报告', '六件套证据、报告号、sha256 与任务号'],
  ['配额与用量', 'GET /v1/stats 的调用量、成功与失败'],
];

export default function LoginBrandAside() {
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

        <h1 className="dg-h2 mt-12 max-w-[420px]">登录，接着看上次那份材料</h1>
        <p className="dg-body mt-5 max-w-[400px]">
          检出记录、证据图、报告编号与哈希都在账号下；一份材料从提交到结论，路径可回放。
        </p>

        <dl className="mt-10 max-w-[440px]">
          {LOGIN_FACTS.map(([key, text]) => (
            <div
              key={key}
              className="grid grid-cols-[96px_minmax(0,1fr)] gap-4 border-t py-3"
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