import { Btn, Section, SectionHead } from '../../design/ui';

const DELIVER = [
  { k: '判定', field: '结论三态 + 置信度', use: '签批、拦截、转人工' },
  { k: '位置', field: '边界框 · 二值掩膜 · 风险热力图', use: '复核人只看标出的区域' },
  { k: '依据', field: '逐条中文理由 + 通道分数 + 分歧度', use: '申诉与质证时的说明材料' },
  { k: '存证', field: 'sha256 哈希 · 报告编号 · 任务号 · 时间', use: '归档与事后回查' },
];

export default function SolutionDeliverables() {
  return (
    <Section tone="surface">
      <SectionHead
        index="交付物"
        title="一次检测返回四件事"
        lead="不是一张结论截图：判定、位置、依据、存证在同一份记录里，接口与报告页读的是同一份。"
        aside={<Btn to="/api-doc" variant="ghost" size="sm">接口与字段</Btn>}
      />
      <div className="dg-card overflow-x-auto">
        <table className="dg-table">
          <thead>
            <tr>
              <th>交付物</th>
              <th>字段</th>
              <th>谁在用</th>
            </tr>
          </thead>
          <tbody>
            {DELIVER.map((d) => (
              <tr key={d.k}>
                <td className="font-medium whitespace-nowrap">{d.k}</td>
                <td className="dg-num text-[12.5px]" style={{ color: 'var(--dg-ink-2)' }}>{d.field}</td>
                <td style={{ color: 'var(--dg-ink-3)' }}>{d.use}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="dg-small mt-3">
        六件套证据中，深度掩膜与簇掩膜为二值图，报告页按需加载；其余四件随单次请求返回。
      </p>
    </Section>
  );
}