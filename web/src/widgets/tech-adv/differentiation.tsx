import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

const DIFF = [
  { n: '单模型一票裁定', g: '只给可疑/不可疑，不定位、不给依据', a: '像素级定位 + 逐条依据 + 通道分数' },
  { n: '商用检测 API', g: '需联网调用，材料外传；成本按次', a: '本地化部署，材料不出域；一次请求返回全链路证据' },
  { n: '文档 OCR / 版式识别', g: '解决“写的是什么”，不解决“原件是否被改”', a: '解决“是不是原件”；可协同，不替代' },
  { n: '内容安全平台', g: '面向平台合规底线的风险标签', a: '面向审核岗的签批依据：结论落到单据与责任人' },
];

export default function TechAdvDifferentiation() {
  return (
    <Section>
      <SectionHead index="07 差异化" title="与既有供给的位置关系" lead="不主张替代，只把判断位置讲清楚：识别解决“写得对不对”，鉴伪解决“是不是原件”。" />
      <div className="dg-card overflow-hidden">
        <table className="dg-table">
          <thead>
            <tr>
              <th>既有路线</th>
              <th>它解决什么</th>
              <th>本作品补什么</th>
            </tr>
          </thead>
          <tbody>
            {DIFF.map((d) => (
              <tr key={d.n}>
                <td className="font-medium">{d.n}</td>
                <td style={{ color: 'var(--dg-ink-2)' }}>{d.g}</td>
                <td style={{ color: 'var(--dg-ink)' }}>{d.a}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
        <div className="dg-small">成果链：2 项授权发明专利 · 1 篇 SCI（JVCIR） · 平台软件（软著拟申请） · 可复现评测脚本</div>
        <Btn to="/free-detect">用一张图验证</Btn>
      </div>
      <div className="mt-6">
        <Honesty>
          上文所有百分比与秒数均来自已落盘的平台自测或论文口径，未使用演示数据；视频 / 音频 / 文本 / 深度伪造为基线实现，
          阈值未标定，跨模态精度不作承诺。
        </Honesty>
      </div>
    </Section>
  );
}