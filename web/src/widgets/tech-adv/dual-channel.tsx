import { Figure, Section, SectionHead, SpineRow } from '../../design/ui';

export default function TechAdvDualChannel() {
  return (
    <Section id="dual" tone="surface">
      <SectionHead
        index="02 双通道与仲裁"
        title="敏感域互补，权重随证据密度自适应"
        lead="深度通道覆盖生成/全局类篡改的统计偏离；传统通道覆盖局部拼贴的内容重复。两路在证据级由仲裁层统一裁决。"
      />
      <div className="grid items-start gap-6 md:grid-cols-2">
        <Figure caption="仲裁四段：S → R → A → D" note="确定性规则">
          <div className="dg-spine pt-1">
            <SpineRow mark="S" title="支撑度 S" value="0.80" note="同源内容重复强度（匹配对密度 / 像素占比）" on />
            <SpineRow mark="R" title="残差 R" value="0.42" note="区域统计偏离强度（深度掩膜）" on />
            <SpineRow mark="A" title="聚合 A" value="w = 0.27" note="权重随证据密度自适应：w < τ 锚定，w ≥ τ 直接并集" on />
            <SpineRow mark="D" title="判定 D" value="一致" note="分歧度 0.38 未越段，输出加权融合结论" on />
          </div>
        </Figure>
        <div>
          <h3 className="dg-h3">三段裁决处理分歧</h3>
          <table className="dg-table mt-3">
            <thead>
              <tr>
                <th>分歧度</th>
                <th>处置</th>
                <th>输出</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>低</td>
                <td>一致</td>
                <td>直接输出，理由一条</td>
              </tr>
              <tr>
                <td>中</td>
                <td>加权融合</td>
                <td>输出结论 + 两路分数</td>
              </tr>
              <tr>
                <td>高</td>
                <td>建议人工复核</td>
                <td>疑篡改，附冲突说明</td>
              </tr>
            </tbody>
          </table>
          <ul className="mt-5 space-y-2 text-[13px]">
            <li>· 同图输入恒定输出，作品级仲裁不引入学习参数</li>
            <li>· 每路带 ms 耗时字段，瓶颈可定位</li>
            <li>· 证据与结论同源：一次请求内完成，不跨接口拼装</li>
          </ul>
        </div>
      </div>
    </Section>
  );
}