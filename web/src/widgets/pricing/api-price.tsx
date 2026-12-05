import { Section, SectionHead } from '../../design/ui';

const API_PRICE = [
  { m: '图片', unit: '¥0.5', bulk: '¥0.3', corp: '¥0.2' },
  { m: '音频', unit: '¥2.0', bulk: '¥1.5', corp: '¥1.0' },
  { m: '视频', unit: '¥10.0', bulk: '¥8.0', corp: '¥6.0' },
  { m: '文本', unit: '¥0.2', bulk: '¥0.15', corp: '¥0.1' },
];

export default function PricingApiPrice() {
  return (
    <Section tone="surface">
      <SectionHead
        index="02 API 按量计费"
        title="按次计价，批量档位写在表里"
        lead="单价为单次调用价格；批量检测按组合计费，1000 次以上额外 9 折，10000 次以上额外 8 折。"
      />
      <div className="dg-card overflow-x-auto">
        <table className="dg-table">
          <thead>
            <tr>
              <th>检测类型</th>
              <th className="num">单价（元/次）</th>
              <th className="num">批量优惠（1000+ 次）</th>
              <th className="num">企业优惠（10000+ 次）</th>
            </tr>
          </thead>
          <tbody>
            {API_PRICE.map((p) => (
              <tr key={p.m}>
                <td className="font-medium">{p.m}检测</td>
                <td className="num">{p.unit}</td>
                <td className="num">{p.bulk}</td>
                <td className="num">{p.corp}</td>
              </tr>
            ))}
            <tr>
              <td className="font-medium">批量检测</td>
              <td style={{ color: 'var(--dg-ink-3)' }}>按组合计费</td>
              <td style={{ color: 'var(--dg-ink-3)' }}>额外 9 折</td>
              <td style={{ color: 'var(--dg-ink-3)' }}>额外 8 折</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="dg-small mt-3">
        计费单位为“一次检测请求”，一张图、一段音视频或一段文本各计一次；失败请求不计费口径以实际账单为准。
      </p>
    </Section>
  );
}