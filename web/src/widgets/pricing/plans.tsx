import { Btn, Section, SectionHead } from '../../design/ui';

type Plan = {
  id: string;
  name: string;
  price: string;
  note: string;
  rows: { k: string; v: string; off?: boolean }[];
  recommended?: boolean;
};

const PLANS: Plan[] = [
  {
    id: 'basic',
    name: '基础版',
    price: '¥2,999',
    note: '适合先跑通一条业务线',
    rows: [
      { k: '图片检测', v: '5,000 次/月' },
      { k: '音频检测', v: '2,000 次/月' },
      { k: '视频检测', v: '500 次/月' },
      { k: '文本检测', v: '10,000 次/月' },
      { k: 'API 密钥', v: '2 个' },
      { k: '详细版报告', v: '含' },
      { k: '批量检测 API', v: '未含', off: true },
      { k: '技术支持', v: '未含', off: true },
    ],
  },
  {
    id: 'standard',
    name: '标准版',
    price: '¥8,999',
    note: '适合多条内容线并行',
    recommended: true,
    rows: [
      { k: '图片检测', v: '20,000 次/月' },
      { k: '音频检测', v: '8,000 次/月' },
      { k: '视频检测', v: '2,000 次/月' },
      { k: '文本检测', v: '50,000 次/月' },
      { k: 'API 密钥', v: '5 个' },
      { k: '详细版报告', v: '含' },
      { k: '批量检测 API', v: '含' },
      { k: '技术支持', v: '7×12 小时' },
    ],
  },
  {
    id: 'premium',
    name: '高级版',
    price: '¥29,999',
    note: '适合平台级批量接入',
    rows: [
      { k: '图片检测', v: '100,000 次/月' },
      { k: '音频检测', v: '40,000 次/月' },
      { k: '视频检测', v: '10,000 次/月' },
      { k: '文本检测', v: '200,000 次/月' },
      { k: 'API 密钥', v: '10 个' },
      { k: '详细版报告', v: '含' },
      { k: '批量检测 API', v: '含' },
      { k: '技术支持', v: '7×24 小时' },
    ],
  },
];

interface PricingPlansProps {
  onPurchase: (packageId: string) => void;
}

export default function PricingPlans({ onPurchase }: PricingPlansProps) {
  return (
    <Section>
      <SectionHead
        index="03 企业套餐"
        title="三档月付，配额和密钥数明码"
        lead="套餐按月度配额计费，超出配额按上面的 API 单价叠加；不适合按量口径时再走私有化报价。"
        aside={<span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>价格单位 · 人民币 · 未税</span>}
      />
      <div className="grid gap-px md:grid-cols-3" style={{ background: 'var(--dg-line)' }}>
        {PLANS.map((p) => (
          <div key={p.id} className="flex flex-col p-7" style={{ background: 'var(--dg-surface)' }}>
            <div className="flex items-baseline justify-between gap-3">
              <h3 className="text-[17px] font-semibold">{p.name}</h3>
              {p.recommended ? <span className="dg-label">推荐</span> : null}
            </div>
            <p className="dg-small mt-1">{p.note}</p>
            <div className="mt-5 flex items-baseline gap-1.5">
              <span className="dg-num text-[32px] font-semibold leading-none tracking-[-0.02em]">{p.price}</span>
              <span className="dg-small">/月</span>
            </div>
            <div className="mt-6 flex-1 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
              {p.rows.map((r) => (
                <div
                  key={r.k}
                  className="flex items-baseline justify-between gap-4 border-b py-2"
                  style={{ borderColor: 'var(--dg-line)' }}
                >
                  <span className="text-[13px]" style={{ color: r.off ? 'var(--dg-ink-3)' : 'var(--dg-ink-2)' }}>{r.k}</span>
                  <span className="dg-num text-[12.5px]" style={{ color: r.off ? 'var(--dg-ink-3)' : 'var(--dg-ink)' }}>{r.v}</span>
                </div>
              ))}
            </div>
            <div className="mt-6">
              <Btn onClick={() => onPurchase(p.id)} className="w-full" variant={p.recommended ? 'primary' : 'ghost'}>
                立即购买
              </Btn>
            </div>
          </div>
        ))}
      </div>
      <p className="dg-small mt-3">
        购买动作会带到企业咨询表单，并预填咨询类型；套餐开通与扣费接口未接入，订单以商务确认为准。
      </p>
    </Section>
  );
}