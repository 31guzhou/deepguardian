import EvidenceGraphView from '../../components/EvidenceGraph';
import type { CrafPayload } from '../../services/api';

interface Props {
  craf: CrafPayload | undefined;
  tone: 'forged' | 'suspect' | 'clear' | 'muted';
}

export default function ReportGraph({ craf, tone }: Props) {
  const graph = craf?.evidence_graph ?? null;
  const graphSummary = graph ? graph.nodes.length + ' 节点 / ' + (graph.edges || []).length + ' 边' : '未返回图谱';

  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
      <div className="dg-wrap py-10">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <div>
            <h2 className="dg-h2">证据图谱</h2>
            <p className="dg-body mt-2 max-w-[720px]">
              裁决阶段生成的节点与边：编码史（Q）调制路由，路由决定命中哪些内核，证据源按权重并入判定。
              点节点可看到它的原始字段与入边理由。
            </p>
          </div>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
            {graphSummary} · mode {String(craf?.mode || '—')}
          </span>
        </div>
        <div className="mt-6">
          {graph ? (
            <EvidenceGraphView graph={graph} tone={tone === 'muted' ? 'suspect' : tone} />
          ) : (
            <div className="dg-card p-6">
              <p className="dg-body" style={{ color: 'var(--dg-ink-3)' }}>
                本报告没有返回证据图谱（report.craf.evidence_graph 为空）。旧版遗留报告或 legacy 两源路径会走到这里；
                重新检测一次即可得到图谱。
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}