import { Btn, Section, SectionHead } from '../../design/ui';

const SAAS = [
  { name: '基础订阅', price: '¥5,999', note: '适合小型企业，包含基础检测功能' },
  { name: '企业订阅', price: '¥19,999', note: '适合中型企业，包含完整功能' },
  { name: '高级订阅', price: '¥59,999', note: '适合大型企业，包含定制化服务' },
];

const SAAS_MERIT = [
  { t: '全托管服务', d: '无需部署和维护基础设施，即开即用' },
  { t: '快速集成', d: '标准 REST 接口，密钥开通后可直接调用' },
  { t: '企业级安全', d: '数据加密、访问控制、调用留痕' },
  { t: '弹性扩展', d: '按业务量调整配额，不按峰值一次性买断' },
  { t: '专业支持', d: '7×24 小时技术支持与咨询服务' },
];

interface PricingSaasProps {
  onConsult: () => void;
}

export default function PricingSaas({ onConsult }: PricingSaasProps) {
  return (
    <Section tone="surface">
      <SectionHead
        index="04 SaaS 订阅"
        title="全托管，不必自己运维推理服务"
        lead="SaaS 订阅与企业套餐是两条独立计费线：前者含托管、升级与技术支持，后者按月度配额结算。"
      />
      <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div>
          {SAAS_MERIT.map((m) => (
            <div key={m.t} className="border-t py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
              <div className="text-[13.5px] font-medium">{m.t}</div>
              <p className="dg-small mt-1">{m.d}</p>
            </div>
          ))}
        </div>
        <div>
          <div className="dg-label">订阅价格 · 未税</div>
          <div className="mt-2">
            {SAAS.map((s) => (
              <div key={s.name} className="flex items-baseline justify-between gap-6 border-t py-4" style={{ borderColor: 'var(--dg-line-2)' }}>
                <div>
                  <div className="text-[14px] font-medium">{s.name}</div>
                  <div className="dg-small mt-0.5">{s.note}</div>
                </div>
                <div className="flex shrink-0 items-baseline gap-1">
                  <span className="dg-num text-[22px] font-semibold leading-none">{s.price}</span>
                  <span className="dg-small">/月</span>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-6">
            <Btn onClick={onConsult}>咨询订阅详情</Btn>
          </div>
        </div>
      </div>
    </Section>
  );
}