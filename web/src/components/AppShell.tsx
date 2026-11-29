import { Link, useLocation } from 'react-router-dom';
import type { ReactNode } from 'react';

const NAV = [
  { to: '/home', label: '产品能力' },
  { to: '/free-detect', label: '免费检测' },
  { to: '/tech-adv', label: '技术优势' },
  { to: '/solution', label: '解决方案' },
  { to: '/pricing', label: '定价' },
  { to: '/api-doc', label: 'API 文档' },
  { to: '/about-us', label: '关于我们' },
];

const DESK_NAV = [
  { to: '/judicial-detect', label: '司法检测', hint: '多文件证据与报告' },
  { to: '/report-detail', label: '报告详情', hint: '证据与仲裁指标' },
  { to: '/user-center', label: '检测记录', hint: '历史任务' },
  { to: '/api-manage', label: 'API 管理', hint: '密钥与调用' },
  { to: '/objection-handle', label: '异议处理', hint: '复核与回应' },
];

function Mark({ size = 26, color }: { size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 26 26" fill="none" stroke={color ?? 'currentColor'} strokeWidth="1.7">
      <path d="M1.5 6.5V1.5h5M24.5 6.5V1.5h-5M1.5 19.5v5h5M24.5 19.5v5h-5" />
      <circle cx="13" cy="13" r="5.6" />
      <circle cx="13" cy="13" r="1.9" fill={color ?? 'currentColor'} stroke="none" />
    </svg>
  );
}

function Brand({ dark = false }: { dark?: boolean }) {
  return (
    <Link to="/home" className="flex items-center gap-3">
      <Mark color={dark ? 'var(--dg-desk-text)' : 'var(--dg-ink)'} />
      <span className="leading-none">
        <span
          className="block text-[16px] font-semibold tracking-[-0.02em]"
          style={{ color: dark ? 'var(--dg-desk-text)' : 'var(--dg-ink)' }}
        >
          DeepGuardian
        </span>
        <span
          className="mt-1.5 block text-[10.5px] tracking-[0.06em]"
          style={{ color: dark ? 'var(--dg-desk-text-2)' : 'var(--dg-ink-3)', fontFamily: 'var(--dg-font-mono)' }}
        >
          数字材料鉴伪引擎
        </span>
      </span>
    </Link>
  );
}

/** 公共站点外壳 */
export function PublicShell({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen" style={{ background: 'var(--dg-paper)' }}>
      <header
        className="dg-noprint sticky top-0 z-50 border-b"
        style={{ borderColor: 'var(--dg-line)', height: 'var(--dg-nav-h)', background: 'rgba(246,245,242,0.88)', backdropFilter: 'blur(10px)' }}
      >
        <div className="dg-wrap flex h-full items-center justify-between">
          <Brand />
          <nav className="hidden items-center gap-8 md:flex">
            {NAV.map((n) => {
              const on = pathname === n.to;
              return (
                <Link
                  key={n.to}
                  to={n.to}
                  className="relative text-[13.5px] transition-colors"
                  style={{ color: on ? 'var(--dg-ink)' : 'var(--dg-ink-2)', fontWeight: on ? 600 : 400 }}
                >
                  {n.label}
                  {on ? (
                    <span
                      className="absolute -bottom-[21px] left-0 right-0 h-[2px]"
                      style={{ background: 'var(--dg-ink)' }}
                    />
                  ) : null}
                </Link>
              );
            })}
          </nav>
          <div className="flex items-center gap-5">
            <Link to="/login" className="text-[13.5px]" style={{ color: 'var(--dg-ink-2)' }}>
              登录
            </Link>
            <Link to="/free-detect" className="dg-btn dg-btn--primary dg-btn--sm">
              免费检测
            </Link>
          </div>
        </div>
      </header>

      <main>{children}</main>

      <footer className="dg-noprint" style={{ background: 'var(--dg-surface-2)', borderTop: '1px solid var(--dg-line)' }}>
        <div className="dg-wrap grid gap-10 py-14 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div>
            <Brand />
            <p className="dg-small mt-5 max-w-[260px]">
              双通道取证 + 证据级仲裁 + CRAF 三源融合。本地化部署，待核验材料不出域。
            </p>
            <p className="dg-num mt-4 text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
              calibrated=false · v2 界面 2026-11-30
            </p>
          </div>
          {[
            { h: '产品', l: [['免费检测', '/free-detect'], ['司法检测', '/judicial-detect'], ['API 文档', '/api-doc']] },
            { h: '能力', l: [['技术优势', '/tech-adv'], ['解决方案', '/solution'], ['定价', '/pricing']] },
            { h: '关于', l: [['关于我们', '/about-us'], ['企业接入', '/enterprise-consult'], ['登录', '/login']] },
          ].map((c) => (
            <div key={c.h}>
              <div className="dg-label mb-4">{c.h}</div>
              <ul className="space-y-2.5 text-[13px]">
                {c.l.map(([t, to]) => (
                  <li key={to}>
                    <Link to={to} style={{ color: 'var(--dg-ink-2)' }}>
                      {t}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div style={{ borderTop: '1px solid var(--dg-line)' }}>
          <div className="dg-wrap flex flex-wrap items-center justify-between gap-3 py-5">
            <span className="dg-small">DeepGuardian · 数字材料智能鉴伪引擎</span>
            <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
              本地化部署 · 材料不出域 · 阈值未完成生产标定
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}

/** 取证台外壳（深色） */
export function DeskShell({
  children,
  title,
  meta,
  actions,
}: {
  children: ReactNode;
  title: string;
  meta?: string;
  actions?: ReactNode;
}) {
  const { pathname } = useLocation();
  return (
    <div className="dg-desk dg-desk-grid min-h-screen">
      <header
        className="dg-noprint sticky top-0 z-40 flex items-center justify-between border-b px-6"
        style={{ borderColor: 'var(--dg-desk-line)', height: 56, background: 'var(--dg-desk)' }}
      >
        <div className="flex items-center gap-8">
          <Brand dark />
          <span className="dg-label hidden md:inline" style={{ color: 'var(--dg-desk-text-2)' }}>取证工作台</span>
        </div>
        <div className="flex items-center gap-3">{actions}</div>
      </header>
      <div className="flex">
        <aside
          className="dg-noprint hidden w-[236px] shrink-0 border-r px-4 py-6 md:block"
          style={{ borderColor: 'var(--dg-desk-line)', minHeight: 'calc(100vh - 56px)' }}
        >
          {DESK_NAV.map((n) => {
            const on = pathname === n.to;
            return (
              <Link
                key={n.to}
                to={n.to}
                className="mb-1 block border-l-2 px-3 py-2.5 transition-colors"
                style={{
                  borderColor: on ? 'var(--dg-desk-accent)' : 'transparent',
                  color: on ? 'var(--dg-desk-text)' : 'var(--dg-desk-text-2)',
                  background: on ? 'rgba(216,162,74,0.07)' : 'transparent',
                }}
              >
                <span className="block text-[13px]" style={{ fontWeight: on ? 600 : 400 }}>{n.label}</span>
                <span className="block text-[11px] opacity-70">{n.hint}</span>
              </Link>
            );
          })}
          <div className="mt-6 border-t pt-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <Link to="/home" className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>← 返回官网</Link>
          </div>
        </aside>
        <div className="min-w-0 flex-1">
          <div className="border-b px-8 py-5" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <h1 className="text-[19px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>{title}</h1>
            {meta ? <p className="mt-1 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{meta}</p> : null}
          </div>
          <div className="px-8 py-7">{children}</div>
        </div>
      </div>
    </div>
  );
}
