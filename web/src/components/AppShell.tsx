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

function Brand({ dark = false }: { dark?: boolean }) {
  return (
    <Link to="/home" className="flex items-center gap-2.5">
      <span
        aria-hidden
        className="inline-block h-6 w-6 border"
        style={{
          borderColor: dark ? 'var(--dg-desk-text)' : 'var(--dg-ink)',
          borderWidth: '1.5px',
          borderRadius: 1,
          boxShadow: dark ? 'inset 0 0 0 3px var(--dg-desk)' : 'inset 0 0 0 3px #fff',
        }}
      />
      <span className="leading-none">
        <span
          className="block text-[15px] font-semibold tracking-[-0.01em]"
          style={{ color: dark ? 'var(--dg-desk-text)' : 'var(--dg-ink)' }}
        >
          DeepGuardian
        </span>
        <span
          className="mt-1 block text-[11px] tracking-[0.02em]"
          style={{ color: dark ? 'var(--dg-desk-text-2)' : 'var(--dg-ink-3)' }}
        >
          数字材料鉴伪引擎
        </span>
      </span>
    </Link>
  );
}

/** 公共站点外壳：顶部导航 + 页脚（营销页 / 免费工具 / 文档） */
export function PublicShell({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen" style={{ background: 'var(--dg-paper)' }}>
      <header
        className="dg-noprint sticky top-0 z-50 border-b bg-white/95 backdrop-blur"
        style={{ borderColor: 'var(--dg-line)', height: 'var(--dg-nav-h)' }}
      >
        <div className="dg-wrap flex h-full items-center justify-between">
          <Brand />
          <nav className="hidden items-center gap-7 md:flex">
            {NAV.map((n) => {
              const on = pathname === n.to;
              return (
                <Link
                  key={n.to}
                  to={n.to}
                  className="text-[13px] transition-colors"
                  style={{
                    color: on ? 'var(--dg-ink)' : 'var(--dg-ink-3)',
                    fontWeight: on ? 600 : 400,
                    borderBottom: on ? '1.5px solid var(--dg-ink)' : '1.5px solid transparent',
                    paddingBottom: 2,
                  }}
                >
                  {n.label}
                </Link>
              );
            })}
          </nav>
          <div className="flex items-center gap-3">
            <Link to="/login" className="text-[13px]" style={{ color: 'var(--dg-ink-3)' }}>
              登录
            </Link>
            <Link to="/free-detect" className="dg-btn dg-btn--primary dg-btn--sm">
              免费检测
            </Link>
          </div>
        </div>
      </header>
      <main>{children}</main>
      <footer className="dg-noprint border-t" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap flex flex-col gap-6 py-10 md:flex-row md:items-start md:justify-between">
          <div className="max-w-sm">
            <Brand />
            <p className="dg-small mt-4">
              双通道取证 + 证据级仲裁 + CRAF 三源融合。本地化部署，待核验材料不出域；阈值未完成生产标定，
              页面所有指标均来自当次推理或已记录的评测结果。
            </p>
          </div>
          <div className="grid grid-cols-2 gap-x-16 gap-y-2 text-[13px] md:grid-cols-3">
            {[
              { t: '/free-detect', l: '免费检测' },
              { t: '/tech-adv', l: '技术优势' },
              { t: '/api-doc', l: 'API 文档' },
              { t: '/judicial-detect', l: '司法检测' },
              { t: '/pricing', l: '定价' },
              { t: '/about-us', l: '关于我们' },
            ].map((x) => (
              <Link key={x.t} to={x.t} style={{ color: 'var(--dg-ink-3)' }}>
                {x.l}
              </Link>
            ))}
          </div>
        </div>
        <div className="border-t py-4" style={{ borderColor: 'var(--dg-line)' }}>
          <div className="dg-wrap dg-small flex flex-wrap justify-between gap-2">
            <span>DeepGuardian · 数字材料智能鉴伪引擎</span>
            <span className="dg-num">calibrated=false · 本地化部署 · 材料不出域</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

/** 取证台外壳：深色顶栏 + 左栏（专业检测 / 司法 / 报告 / 管理） */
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
    <div className="dg-desk min-h-screen" style={{ background: 'var(--dg-desk)' }}>
      <header
        className="dg-noprint sticky top-0 z-40 flex items-center justify-between border-b px-6"
        style={{ borderColor: 'var(--dg-desk-line)', height: 52, background: 'var(--dg-desk)' }}
      >
        <div className="flex items-center gap-8">
          <Brand dark />
          <span className="dg-label hidden md:inline">取证工作台</span>
        </div>
        <div className="flex items-center gap-3">{actions}</div>
      </header>
      <div className="flex">
        <aside
          className="dg-noprint hidden w-[232px] shrink-0 border-r px-4 py-6 md:block"
          style={{ borderColor: 'var(--dg-desk-line)', minHeight: 'calc(100vh - 52px)' }}
        >
          {DESK_NAV.map((n) => {
            const on = pathname === n.to;
            return (
              <Link
                key={n.to}
                to={n.to}
                className="mb-1 block border-l-2 px-3 py-2 transition-colors"
                style={{
                  borderColor: on ? 'var(--dg-desk-accent)' : 'transparent',
                  color: on ? 'var(--dg-desk-text)' : 'var(--dg-desk-text-2)',
                  background: on ? 'rgba(200,150,62,0.06)' : 'transparent',
                }}
              >
                <span className="block text-[13px]" style={{ fontWeight: on ? 600 : 400 }}>
                  {n.label}
                </span>
                <span className="block text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {n.hint}
                </span>
              </Link>
            );
          })}
          <div className="mt-6 border-t pt-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <Link to="/home" className="text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              ← 返回官网
            </Link>
          </div>
        </aside>
        <div className="min-w-0 flex-1">
          <div className="border-b px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <h1 className="text-[18px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>
              {title}
            </h1>
            {meta ? <p className="mt-1 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>{meta}</p> : null}
          </div>
          <div className="px-6 py-6">{children}</div>
        </div>
      </div>
    </div>
  );
}
