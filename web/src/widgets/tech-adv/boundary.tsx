import { Section, SectionHead } from '../../design/ui';

export default function TechAdvBoundary() {
  return (
    <Section id="limit" tone="band">
      <SectionHead
        index="06 能力边界"
        title="尚未做到的事，写在同一页"
        lead="把边界放在技术页而不是藏进文档：评审能问到的，这里先答。"
      />
      <div className="grid gap-4 md:grid-cols-2">
        {[
          ['阈值未完成生产标定', '当前所有阈值均为初值，calibrated=false。敏感性扫描已覆盖三轴，但未做留出集标定，因此不主张跨数据集精度。'],
          ['移除类（inpainting）像素定位弱', 'realB 上 removal 像素 F1 0.074 / IoU 0.035；判定可给，定位不可用。'],
          ['小规模评测集无统计效力', 'realB 仅 104 幅、无负样本，只能看趋势，不能作为精度结论。'],
          ['消融未能分离 N 源与 K6 贡献', 'N-source 行与 K6 行数值同值，说明当前消融设计还测不出两者差异。'],
        ].map(([t, d], i) => (
          <div key={t} className="dg-card p-5">
            <div className="dg-num text-[11px]" style={{ color: 'var(--dg-suspect)' }}>缺口 0{i + 1}</div>
            <div className="mt-1.5 text-[13px] font-medium">{t}</div>
            <p className="dg-small mt-1.5">{d}</p>
          </div>
        ))}
      </div>
    </Section>
  );
}