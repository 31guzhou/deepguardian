import { Btn, Section, SectionHead } from '../../design/ui';

const EVAL = [
  { b: 'MICC-F600', c: '平台自测', p: '90.1', r: '91.1', f1: '90.6', note: '逐图结果已落盘，可重跑' },
  { b: 'MICC-F600', c: '论文协议', p: '—', r: '—', f1: '89.14', note: 'JVCIR 论文口径，非平台复现' },
  { b: '微信压缩（社交传播）', c: '论文协议', p: '—', r: '—', f1: '52.33', note: '同一协议下八个对比方法 F1 均跌破 50' },
  { b: '仲裁融合 vs 最强单通道', c: '可复现脚本', p: '—', r: '—', f1: '0.906', note: '单通道 0.658 / 0.810；Wilcoxon p=5.4×10⁻⁴' },
  { b: 'CASIA v2.0 Oracle 上界', c: '可复现脚本', p: '—', r: '—', f1: '0.717', note: '逐图最优通道上界，估计融合空间' },
];

export default function TechAdvEvaluation() {
  return (
    <Section id="eval">
      <SectionHead
        index="05 实测与评测"
        title="每个数字都带口径"
        lead="平台自测、论文协议、可复现脚本三种口径分开写。逐图结果全部落盘，可重跑，不用口头数字。"
        aside={<Btn to="/api-doc" variant="ghost" size="sm">接口与字段</Btn>}
      />
      <div className="dg-card overflow-x-auto">
        <table className="dg-table">
          <thead>
            <tr>
              <th>基准 / 对比</th>
              <th>口径</th>
              <th className="num">P</th>
              <th className="num">R</th>
              <th className="num">F1</th>
              <th>说明</th>
            </tr>
          </thead>
          <tbody>
            {EVAL.map((e) => (
              <tr key={e.b}>
                <td className="font-medium">{e.b}</td>
                <td style={{ color: 'var(--dg-ink-3)' }}>{e.c}</td>
                <td className="num">{e.p}</td>
                <td className="num">{e.r}</td>
                <td className="num">{e.f1}</td>
                <td style={{ color: 'var(--dg-ink-3)' }}>{e.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-4">
        {[
          ['10–25 s', '单图端到端（本地）'],
          ['0.5 s', '深度纯推理'],
          ['20.2 s', '传统通道（高分辨率）'],
          ['14 s/幅', '连续批处理'],
        ].map(([v, l]) => (
          <div key={l} className="dg-card p-4">
            <div className="dg-num text-[20px] font-semibold">{v}</div>
            <div className="dg-small mt-1">{l}</div>
          </div>
        ))}
      </div>
    </Section>
  );
}