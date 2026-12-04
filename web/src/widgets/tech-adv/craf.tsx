import { Figure, ScoreBar, Section, SectionHead } from '../../design/ui';

export default function TechAdvCraf() {
  return (
    <Section id="craf">
      <SectionHead
        index="03 CRAF 三源"
        title="把取证拆成四段，每段可读"
        lead="CRAF = 支撑 → 残差 → 聚合 → 判定。三源分别来自课题组自研的稀疏核、稠密核与块级 DCT+Q 工作，按锚定噪声或统一裁决。"
      />
      <div className="grid items-start gap-6 md:grid-cols-[1fr_1fr]">
        <Figure caption="三源分数与 τ 阈值位" note="calibrated=false">
          <div className="space-y-3.5">
            <ScoreBar label="sparse 稀疏核 K1–K4" value={0.801} tau={0.5} note="w ≥ τ：直接进入并集" />
            <ScoreBar label="dense 稠密核 K5-C / K5-D" value={0.418} tau={0.5} note="w < τ：锚定，降权并入" />
            <ScoreBar label="block 块级 K6（DCT + Q）" value={0.38} tau={0.5} note="w < τ：锚定，降权并入" />
          </div>
        </Figure>
        <Figure caption="证据图：节点与边显式输出" note="示意 · 源 / 中间量 / 结论">
          <svg viewBox="0 0 320 190" className="mx-auto w-full" style={{ maxWidth: 460 }}>
            <g stroke="var(--dg-line-2)" strokeWidth="1" fill="none">
              <path d="M40 30 L100 60" />
              <path d="M40 30 L100 120" />
              <path d="M100 60 L170 60" />
              <path d="M100 120 L170 100" />
              <path d="M170 60 L245 80" />
              <path d="M170 100 L245 80" />
              <path d="M245 80 L290 130" />
            </g>
            {[
              [40, 30, 'IMG'],
              [100, 60, 'K1'],
              [100, 120, 'K3'],
              [170, 60, 'S'],
              [170, 100, 'R'],
              [245, 80, 'A'],
              [290, 130, 'D'],
            ].map(([x, y, t]) => (
              <g key={String(t)}>
                <rect x={Number(x) - 15} y={Number(y) - 9} width="30" height="18" fill="var(--dg-surface)" stroke="var(--dg-ink-3)" />
                <text x={Number(x)} y={Number(y) + 3.5} textAnchor="middle" fontSize="8" fill="var(--dg-ink)" fontFamily="var(--dg-font-mono)">
                  {t}
                </text>
              </g>
            ))}
          </svg>
        </Figure>
      </div>
      <div className="mt-6 grid gap-3 md:grid-cols-3">
        {[
          ['锚定而非丢弃', 'w < τ 的源不被剔除，按权重降权并入，避免小证据被静默吞掉'],
          ['两源并集', 'w ≥ τ 的源直接进入并集，保证强证据不被稀释'],
          ['结果可回放', '节点、边、权重、依据全部落盘，报告与接口返回同一份'],
        ].map(([t, d]) => (
          <div key={t} className="dg-card p-4">
            <div className="text-[13px] font-medium">{t}</div>
            <p className="dg-small mt-1.5">{d}</p>
          </div>
        ))}
      </div>
    </Section>
  );
}