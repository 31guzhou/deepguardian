import type { CSSProperties, ReactNode } from 'react';
import { Link } from 'react-router-dom';

type BtnVariant = 'primary' | 'ghost' | 'invert' | 'outline-invert';

type BtnProps = {
  to?: string;
  children: ReactNode;
  variant?: BtnVariant;
  size?: 'md' | 'sm';
  onClick?: () => void;
  type?: 'button' | 'submit';
  disabled?: boolean;
  className?: string;
};

export function Btn({ to, children, variant = 'primary', size = 'md', onClick, type = 'button', disabled, className }: BtnProps) {
  const variantCls: Record<BtnVariant, string> = {
    primary: 'dg-btn--primary',
    ghost: 'dg-btn--ghost',
    invert: 'dg-btn--invert',
    'outline-invert': 'dg-btn--outline-invert',
  };
  const cls = ['dg-btn', variantCls[variant], size === 'sm' ? 'dg-btn--sm' : '', className ?? '']
    .filter(Boolean)
    .join(' ');
  if (to) {
    return (
      <Link to={to} className={cls}>
        {children}
      </Link>
    );
  }
  return (
    <button type={type} className={cls} onClick={onClick} disabled={disabled}>
      {children}
    </button>
  );
}

export function Pill({
  tone = 'muted',
  children,
}: {
  tone?: 'forged' | 'suspect' | 'clear' | 'muted';
  children: ReactNode;
}) {
  const toneCls = {
    forged: 'dg-pill--forged',
    suspect: 'dg-pill--suspect',
    clear: 'dg-pill--clear',
    muted: 'dg-pill--muted',
  } as const;
  return <span className={'dg-pill ' + toneCls[tone]}>{children}</span>;
}

export function Section({
  children,
  tone = 'paper',
  id,
}: {
  children: ReactNode;
  tone?: 'paper' | 'surface' | 'band';
  id?: string;
}) {
  const bg = tone === 'surface' ? 'var(--dg-surface)' : tone === 'band' ? 'var(--dg-surface-2)' : 'transparent';
  return (
    <section id={id} className="dg-section border-t" style={{ background: bg, borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap">{children}</div>
    </section>
  );
}

export function SectionHead({
  index,
  title,
  lead,
  aside,
}: {
  index?: string;
  title: string;
  lead?: string;
  aside?: ReactNode;
}) {
  return (
    <div className="mb-8 flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div className="max-w-2xl">
        {index ? <div className="dg-label mb-2">{index}</div> : null}
        <h2 className="dg-h2">{title}</h2>
        {lead ? <p className="dg-body mt-2">{lead}</p> : null}
      </div>
      {aside ? <div className="shrink-0">{aside}</div> : null}
    </div>
  );
}

export function Metric({ value, unit, label, note }: { value: string; unit?: string; label: string; note?: string }) {
  return (
    <div className="border-l pl-5" style={{ borderColor: 'var(--dg-line-2)' }}>
      <div className="flex items-baseline gap-1">
        <span className="dg-num text-[30px] font-semibold leading-none">{value}</span>
        {unit ? <span className="dg-small">{unit}</span> : null}
      </div>
      <div className="mt-2 text-[13px]">{label}</div>
      {note ? <div className="dg-small mt-1">{note}</div> : null}
    </div>
  );
}

export function ScoreBar({
  label,
  value,
  tau,
  note,
}: {
  label: string;
  value: number;
  tau?: number;
  note?: string;
}) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <span className="text-[13px]">{label}</span>
        <span className="dg-num text-[12px]" style={{ color: 'var(--dg-ink-3)' }}>
          {value.toFixed(3)}
        </span>
      </div>
      <div className={tau == null ? 'dg-bar' : 'dg-bar dg-bar--tau'} style={tau == null ? undefined : ({ '--tau': tau * 100 + '%' } as CSSProperties)}>
        <i style={{ width: pct + '%' }} />
      </div>
      {note ? <div className="dg-small mt-1.5">{note}</div> : null}
    </div>
  );
}

export function SpineRow({
  mark,
  title,
  value,
  note,
  on,
  children,
}: {
  mark: string;
  title: string;
  value?: string;
  note?: string;
  on?: boolean;
  children?: ReactNode;
}) {
  return (
    <div className="dg-spine-row" data-mark={mark} data-state={on ? 'on' : undefined}>
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[13px] font-medium">{title}</span>
        {value ? <span className="dg-num text-[12px]" style={{ color: 'var(--dg-ink-3)' }}>{value}</span> : null}
      </div>
      {note ? <div className="dg-small mt-0.5">{note}</div> : null}
      {children}
    </div>
  );
}

/** 诚实声明条：把“未标定 / 未触发 / 边界”放在页面上，而不是藏进文档 */
export function Honesty({ children }: { children: ReactNode }) {
  return (
    <div className="border-l-2 py-1 pl-4" style={{ borderColor: 'var(--dg-suspect)', background: 'var(--dg-suspect-soft)' }}>
      <p className="text-[13px]" style={{ color: 'var(--dg-c-6b4d16)' }}>{children}</p>
    </div>
  );
}

export function Figure({ children, caption, note }: { children: ReactNode; caption: string; note?: string }) {
  return (
    <figure className="dg-card">
      <div className="p-4">{children}</div>
      <figcaption className="flex flex-wrap items-baseline justify-between gap-2 border-t px-4 py-2.5" style={{ borderColor: 'var(--dg-line)' }}>
        <span className="text-[12px]" style={{ color: 'var(--dg-ink-2)' }}>{caption}</span>
        {note ? <span className="dg-label">{note}</span> : null}
      </figcaption>
    </figure>
  );
}
