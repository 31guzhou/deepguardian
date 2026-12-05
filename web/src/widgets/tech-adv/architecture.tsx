import { Section, SectionHead } from '../../design/ui';

const LAYERS = [
  { l: '交互层', d: '核验员 · 复核员 · 管理员 · 企业客户四类角色的入口', k: 'React 19 + Vite' },
  { l: '接口层', d: '快速检测与专业检测两个入口，外加五模态 REST 接口', k: '/v1/detect/*' },
  { l: '取证层', d: '深度分割通道 ∥ 复制移动取证通道，并行执行', k: 'MVSS-Net / ResFCN / TS+VCS' },
  { l: '裁决层', d: '证据级权重分配、分歧三段裁决、逐条中文依据', k: 'CRAF S→R→A→D' },
  { l: '产物层', d: '六件套证据图、检测报告、哈希存证、任务号', k: 'evidence + report' },
  { l: '数据层', d: '任务 / 结果 / 仲裁 / 证据 / 报告五域，十一张表', k: 'MySQL · Redis · MinIO' },
];

export default function TechAdvArchitecture() {
  return (
    <Section id="arch">
      <SectionHead
        index="01 总体架构"
        title="六层分工，两路证据独立完整"
        lead="交互、接口、取证、裁决、产物、数据。两路证据各自序列化、互不拆表，只在裁决层汇合。"
      />
      <div className="dg-card overflow-hidden">
        {LAYERS.map((x, i) => (
          <div
            key={x.l}
            className="grid grid-cols-1 gap-1 border-b px-5 py-3.5 md:grid-cols-[120px_1fr_180px] md:items-center"
            style={{ borderColor: 'var(--dg-line)', borderBottomWidth: i === LAYERS.length - 1 ? 0 : 1 }}
          >
            <span className="text-[13px] font-medium">{x.l}</span>
            <span className="dg-body text-[13px]">{x.d}</span>
            <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{x.k}</span>
          </div>
        ))}
      </div>
      <p className="dg-small mt-3">
        职责边界：本作品承担取证与裁决（双通道取证、证据级仲裁、逐条依据、证据落盘）；业务流转、报告排版与账号配额由平台承担。
      </p>
    </Section>
  );
}