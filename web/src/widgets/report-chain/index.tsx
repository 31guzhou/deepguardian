import type { ChainStep, RationaleItem } from '../../services/api';

interface Props {
  rationale: RationaleItem[];
  chain: ChainStep[];
}

export default function ReportChain({ rationale, chain }: Props) {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap grid gap-10 py-10 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div>
          <h2 className="dg-h2">判定依据</h2>
          {rationale.length > 0 ? (
            <ol className="mt-5 space-y-3">
              {rationale.map((r, i) => (
                <li key={r.code + i} className="border-l pl-4" style={{ borderColor: 'var(--dg-line-2)' }}>
                  <div className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>{r.code}</div>
                  <div className="mt-1 text-[13.5px]" style={{ color: 'var(--dg-ink-2)' }}>{r.text}</div>
                </li>
              ))}
            </ol>
          ) : (
            <p className="dg-body mt-5" style={{ color: 'var(--dg-ink-3)' }}>
              本报告未返回逐条依据（rationale 为空）。仲裁中间量已在上方列出，可据此复核。
            </p>
          )}
        </div>
        <div>
          <h2 className="dg-h2">证据链</h2>
          <div className="dg-spine mt-5">
            {chain.length > 0 ? chain.map((c, i) => (
              <div key={c.step + i} className="dg-spine-row" data-mark={String(i + 1)} data-state="on">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-[13px] font-medium">{c.step}</span>
                  <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{c.at || '—'}</span>
                </div>
                <div className="dg-num mt-1 break-all text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
                  {c.report_sha256 || c.sha256 || ''}
                </div>
              </div>
            )) : <p className="dg-small">本报告未返回链路步骤。</p>}
          </div>
        </div>
      </div>
    </section>
  );
}