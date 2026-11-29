import { useMemo, useState } from 'react';
import type { EvidenceGraph, EvidenceGraphNode } from '../services/api';

const KIND_ZH: Record<string, string> = {
  quality: '编码史',
  routing: '路由',
  kernel: '内核',
  evidence: '证据源',
  verdict: '判定',
};
const KIND_ORDER = ['quality', 'routing', 'kernel', 'evidence', 'verdict'];

const COLOR: Record<string, { stroke: string; fill: string; text: string }> = {
  forged: { stroke: 'var(--dg-forged)', fill: 'var(--dg-forged-soft)', text: 'var(--dg-forged)' },
  suspect: { stroke: 'var(--dg-suspect)', fill: 'var(--dg-suspect-soft)', text: 'var(--dg-suspect)' },
  clear: { stroke: 'var(--dg-clear)', fill: 'var(--dg-clear-soft)', text: 'var(--dg-clear)' },
};

const ALIAS: Record<string, string> = {
  score: '',
  s: '',
  w: 'w',
  confidence: 'conf',
  qf: 'qf',
  area_ratio: 'area',
  clusters: '簇',
  double: '双压',
};
const NUM_KEYS = ['score', 's', 'confidence', 'qf', 'w', 'area_ratio', 'clusters', 'double'];

function fmtNum(v: number): string {
  return Number.isInteger(v) ? String(v) : v.toFixed(3);
}

/** 节点小字：只放最有信息量的一两个数，避免撑破 150px 的框。 */
function summary(node: EvidenceGraphNode): string {
  const v = node.value || {};
  const parts: string[] = [];
  for (const k of NUM_KEYS) {
    const raw = v[k];
    if (typeof raw !== 'number') continue;
    const alias = ALIAS[k] ?? k;
    parts.push(alias ? alias + ' ' + fmtNum(raw) : fmtNum(raw));
    if (parts.length >= 2) break;
  }
  if (parts.length === 0 && Array.isArray(v.kernels)) parts.push(String((v.kernels as string[]).length) + ' 内核');
  const s = parts.join(' · ');
  return s.length > 18 ? s.slice(0, 17) + '…' : s;
}

function detailRows(node: EvidenceGraphNode): Array<[string, string]> {
  const v = node.value || {};
  const rows: Array<[string, string]> = [];
  for (const [k, raw] of Object.entries(v)) {
    if (raw === null || raw === undefined) continue;
    if (typeof raw === 'number') rows.push([k, Number.isInteger(raw) ? String(raw) : raw.toFixed(4)]);
    else if (typeof raw === 'boolean') rows.push([k, raw ? 'true' : 'false']);
    else if (Array.isArray(raw)) rows.push([k, raw.length ? raw.map(String).join(', ') : '（空）']);
    else if (typeof raw === 'object') rows.push([k, JSON.stringify(raw)]);
    else rows.push([k, String(raw)]);
  }
  return rows;
}

export default function EvidenceGraphView({
  graph,
  tone = 'forged',
}: {
  graph: EvidenceGraph;
  tone?: 'forged' | 'suspect' | 'clear';
}) {
  const [active, setActive] = useState<string | null>(null);
  const nodes = graph.nodes || [];
  const edges = graph.edges || [];

  const layout = useMemo(() => {
    const W = 1000;
    const H = Math.max(340, 80 + 60 * Math.max(1, Math.max(...KIND_ORDER.map((k) => nodes.filter((n) => n.kind === k).length))));
    const PW = 150;
    const PH = 48;
    const cols = KIND_ORDER.map((kind) => ({ kind, items: nodes.filter((n) => n.kind === kind) }));
    const maxCols = Math.max(1, cols.length);
    const leftPad = 24;
    const usable = W - leftPad * 2 - PW;
    const pos = new Map<string, { x: number; y: number }>();
    cols.forEach((col, ci) => {
      const cx = leftPad + PW / 2 + (maxCols === 1 ? usable / 2 : (ci / (maxCols - 1)) * usable);
      const n = col.items.length;
      const top = 34;
      const span = H - top - 24 - PH;
      col.items.forEach((node, ni) => {
        const cy = n === 1 ? top + span / 2 : top + (ni / (n - 1)) * span;
        pos.set(node.id, { x: cx, y: cy + PH / 2 });
      });
    });
    return { W, H, PW, PH, pos, cols };
  }, [nodes]);

  const activeNode = nodes.find((n) => n.id === active) || null;
  const activeEdges = edges.filter((e) => e.from === active || e.to === active);

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
      <div className="dg-card dg-crop overflow-hidden" style={{ color: 'var(--dg-ink-3)' }}>
        <svg viewBox={'0 0 ' + layout.W + ' ' + layout.H} className="w-full" style={{ display: 'block' }}>
          {edges.map((e) => {
            const a = layout.pos.get(e.from);
            const b = layout.pos.get(e.to);
            if (!a || !b) return null;
            const on = active === e.from || active === e.to;
            const d = 'M ' + (a.x + layout.PW / 2) + ' ' + a.y + ' C ' + (a.x + layout.PW / 2 + 60) + ' ' + a.y + ', ' + (b.x - layout.PW / 2 - 60) + ' ' + b.y + ', ' + (b.x - layout.PW / 2) + ' ' + b.y;
            return (
              <g key={e.from + '->' + e.to}>
                <path d={d} fill="none" stroke={on ? 'var(--dg-ink)' : 'var(--dg-line-2)'} strokeWidth={on ? 1.6 : 1} />
                <title>{e.from + ' → ' + e.to + '：' + e.why}</title>
              </g>
            );
          })}
          {layout.cols.map((col, ci) => (
            <text
              key={col.kind + '-h'}
              x={layout.pos.get(col.items[0]?.id || '')?.x ?? 24 + ci * 200}
              y={16}
              textAnchor="middle"
              fontSize="10"
              fill="var(--dg-ink-3)"
              fontFamily="var(--dg-font-mono)"
            >
              {KIND_ZH[col.kind] || col.kind}
            </text>
          ))}
          {nodes.map((node) => {
            const p = layout.pos.get(node.id);
            if (!p) return null;
            const isVerdict = node.kind === 'verdict';
            const on = active === node.id;
            const c = COLOR[tone];
            const stroke = isVerdict ? c.stroke : on ? 'var(--dg-ink)' : 'var(--dg-line-2)';
            const fill = isVerdict ? c.fill : on ? 'var(--dg-surface-2)' : 'var(--dg-surface)';
            return (
              <g
                key={node.id}
                role="button"
                tabIndex={0}
                onClick={() => setActive(active === node.id ? null : node.id)}
                onKeyDown={(ev) => {
                  if (ev.key === 'Enter' || ev.key === ' ') setActive(active === node.id ? null : node.id);
                }}
                style={{ cursor: 'pointer' }}
              >
                <title>{node.label + '（' + (KIND_ZH[node.kind] || node.kind) + '）'}</title>
                <rect
                  x={p.x - layout.PW / 2}
                  y={p.y - layout.PH / 2}
                  width={layout.PW}
                  height={layout.PH}
                  rx="2"
                  fill={fill}
                  stroke={stroke}
                  strokeWidth={on ? 1.6 : 1}
                />
                <text x={p.x} y={p.y - 3} textAnchor="middle" fontSize="12" fill={isVerdict ? c.text : 'var(--dg-ink)'}>
                  {node.label}
                </text>
                <text
                  x={p.x}
                  y={p.y + 13}
                  textAnchor="middle"
                  fontSize="9.5"
                  fill="var(--dg-ink-3)"
                  fontFamily="var(--dg-font-mono)"
                >
                  {summary(node)}
                </text>
              </g>
            );
          })}
        </svg>
        <div className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2.5" style={{ borderColor: 'var(--dg-line)' }}>
          <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
            {nodes.length} 节点 / {edges.length} 边 · 点节点看明细与入边理由
          </span>
          <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
            source: craf.evidence_graph
          </span>
        </div>
      </div>

      <div>
        {activeNode ? (
          <div className="dg-card p-4">
            <div className="dg-label">{KIND_ZH[activeNode.kind] || activeNode.kind} · {activeNode.id}</div>
            <div className="mt-1.5 text-[14px] font-medium">{activeNode.label}</div>
            {activeNode.source ? (
              <div className="dg-num mt-1 text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>source {activeNode.source}</div>
            ) : null}
            <table className="dg-table mt-3">
              <tbody>
                {detailRows(activeNode).map(([k, v]) => (
                  <tr key={k}>
                    <td style={{ color: 'var(--dg-ink-3)', width: '44%', padding: '7px 8px' }}>{k}</td>
                    <td className="num" style={{ padding: '7px 8px' }}>{v}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {activeEdges.length > 0 ? (
              <div className="mt-3 border-t pt-3" style={{ borderColor: 'var(--dg-line)' }}>
                <div className="dg-label mb-2">关联边</div>
                {activeEdges.map((e) => (
                  <div key={e.from + e.to} className="mb-1.5 text-[12px]" style={{ color: 'var(--dg-ink-2)' }}>
                    <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>{e.from} → {e.to}</span>
                    <div>{e.why}</div>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : (
          <div className="dg-card p-4">
            <div className="dg-label">节点明细</div>
            <p className="dg-small mt-2">
              图谱由后端在裁决阶段生成：编码史 → 路由 → 内核 → 证据源 → 判定。点任意节点查看它的字段与入边理由。
            </p>
            <div className="mt-3 space-y-1.5">
              {KIND_ORDER.filter((k) => nodes.some((n) => n.kind === k)).map((k) => (
                <div key={k} className="flex items-center justify-between text-[12px]">
                  <span style={{ color: 'var(--dg-ink-2)' }}>{KIND_ZH[k] || k}</span>
                  <span className="dg-num" style={{ color: 'var(--dg-ink-3)' }}>{nodes.filter((n) => n.kind === k).length}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
