import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

const PRIVATE_MERIT = [
  { t: '数据本地化', d: '所有数据存储在企业内部，材料不出域' },
  { t: '定制化配置', d: '按企业需求配置检测通道与报告详略' },
  { t: '独立部署', d: '独立服务器与网络环境，避免外部依赖' },
  { t: '合规对接', d: '满足金融、政府等行业的合规要求' },
  { t: '专属支持', d: '专属技术对接与定期维护服务' },
];

interface PricingPrivateDeployProps {
  onConsult: () => void;
}

export default function PricingPrivateDeploy({ onConsult }: PricingPrivateDeployProps) {
  return (
    <Section>
      <SectionHead
        index="05 私有化部署"
        title="材料不出域时，按环境报价"
        lead="私有化部署按企业规模、功能需求、部署环境三项定价，不挂公开价目：报价前先确认推理资源与网络边界。"
      />
      <div className="grid gap-12 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
        <div>
          {PRIVATE_MERIT.map((m) => (
            <div key={m.t} className="grid gap-1 border-t py-3.5 md:grid-cols-[140px_1fr]" style={{ borderColor: 'var(--dg-line)' }}>
              <span className="text-[13.5px] font-medium">{m.t}</span>
              <span className="dg-small">{m.d}</span>
            </div>
          ))}
        </div>
        <div className="dg-card p-6">
          <div className="dg-label">定制化报价</div>
          <p className="dg-body mt-3 text-[13.5px]">
            私有化部署根据企业规模、功能需求、部署环境等因素定制报价。请在企业咨询表单里注明
            模态范围、并发量与是否允许外网更新模型权重，我们会按这三项给出部署清单。
          </p>
          <div className="mt-6 space-y-3">
            <Btn onClick={onConsult} className="w-full">联系我们</Btn>
            <Btn to="/api-doc" variant="ghost" className="w-full">先看接口契约</Btn>
          </div>
          <div className="mt-6 border-t pt-4" style={{ borderColor: 'var(--dg-line)' }}>
            <p className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
              报价要素 · 模态范围 / 并发量 / 部署环境
            </p>
          </div>
        </div>
      </div>
      <div className="mt-6">
        <Honesty>
          价格口径：以上单价与套餐价均为页面价目，未含税、未含定制开发；配额与扣费由后端计量接口决定，本页不自行计算账单。
          阈值仍未完成生产标定（calibrated = false），价格不构成精度承诺。
        </Honesty>
      </div>
    </Section>
  );
}