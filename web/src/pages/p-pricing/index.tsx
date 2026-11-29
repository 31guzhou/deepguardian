import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

const FREE = [
  { m: '图片', quota: '50', fmt: 'JPG / PNG / WEBP', cap: '10 MB' },
  { m: '音频', quota: '30', fmt: 'MP3 / WAV / FLAC', cap: '50 MB' },
  { m: '视频', quota: '10', fmt: 'MP4 / AVI / MOV', cap: '200 MB' },
  { m: '文本', quota: '100', fmt: '纯文本粘贴', cap: '无字数限制' },
];

const API_PRICE = [
  { m: '图片', unit: '¥0.5', bulk: '¥0.3', corp: '¥0.2' },
  { m: '音频', unit: '¥2.0', bulk: '¥1.5', corp: '¥1.0' },
  { m: '视频', unit: '¥10.0', bulk: '¥8.0', corp: '¥6.0' },
  { m: '文本', unit: '¥0.2', bulk: '¥0.15', corp: '¥0.1' },
];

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

const PRIVATE_MERIT = [
  { t: '数据本地化', d: '所有数据存储在企业内部，材料不出域' },
  { t: '定制化配置', d: '按企业需求配置检测通道与报告详略' },
  { t: '独立部署', d: '独立服务器与网络环境，避免外部依赖' },
  { t: '合规对接', d: '满足金融、政府等行业的合规要求' },
  { t: '专属支持', d: '专属技术对接与定期维护服务' },
];

export default function PricingPage() {
  const navigate = useNavigate();

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '定价 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const handlePackagePurchase = (packageId: string) => {
    navigate(`/enterprise-consult?package_id=${packageId}`);
  };

  const handleSaasConsult = () => {
    navigate('/enterprise-consult?type=saas_subscription');
  };

  const handlePrivateConsult = () => {
    navigate('/enterprise-consult?type=private_deployment');
  };

  return (
    <PublicShell>
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap py-16">
          <p className="dg-label">定价 / PRICING</p>
          <h1 className="dg-display mt-5" style={{ maxWidth: 820 }}>
            价格写在页面上，
            <br />
            <em>口径写在旁边</em>
          </h1>
          <p className="dg-lede mt-6 max-w-[620px]">
            免费额度、按量单价、企业套餐、SaaS 订阅、私有化部署，五条计费线各自独立。
            没有“联系销售才知道价格”的档位，也没有按次之外的隐藏项。
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Btn to="/free-detect">先用免费额度</Btn>
            <Btn to="/enterprise-consult" variant="ghost">企业接入</Btn>
          </div>
          <div className="mt-12 grid gap-8 border-t pt-6 sm:grid-cols-3" style={{ borderColor: 'var(--dg-line-2)' }}>
            {[
              ['4', '免费模态', '图片 50 / 音频 30 / 视频 10 / 文本 100，按次每月'],
              ['¥0.2', 'API 起价', '文本检测单价，随批量档位下探至 ¥0.1'],
              ['¥2,999', '企业套餐起价', '基础版月费，含 4 模态配额与 2 个密钥'],
            ].map(([v, t, d]) => (
              <div key={t}>
                <div className="flex items-baseline gap-2">
                  <span className="dg-num text-[24px] font-semibold leading-none">{v}</span>
                  <span className="text-[12.5px] font-medium">{t}</span>
                </div>
                <div className="dg-small mt-2">{d}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <Section>
        <SectionHead
          index="01 免费公众服务"
          title="四种模态的基础额度，不绑支付方式"
          lead="为普通用户提供基础的媒体真伪检测服务：额度按自然月计，结果为基础版报告，支持异议处理。"
        />
        <div className="dg-card overflow-x-auto">
          <table className="dg-table">
            <thead>
              <tr>
                <th>模态</th>
                <th className="num">月额度（次）</th>
                <th>支持格式</th>
                <th className="num">单文件上限</th>
                <th>结果</th>
              </tr>
            </thead>
            <tbody>
              {FREE.map((f) => (
                <tr key={f.m}>
                  <td className="font-medium">{f.m}检测</td>
                  <td className="num">{f.quota}</td>
                  <td className="dg-num text-[12.5px]" style={{ color: 'var(--dg-ink-2)' }}>{f.fmt}</td>
                  <td className="num">{f.cap}</td>
                  <td style={{ color: 'var(--dg-ink-3)' }}>基础版报告</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {[
            '处理优先级：标准队列，与付费任务同队列不同优先级',
            '支持异议处理：对结论有异议可在报告页发起复核',
            '检测结果为基础版报告，证据图按需加载',
            '免费额度按账号计，不随 API 密钥消耗',
          ].map((t) => (
            <p key={t} className="dg-small flex gap-2">
              <span style={{ color: 'var(--dg-ink-3)' }}>—</span>
              <span>{t}</span>
            </p>
          ))}
        </div>
      </Section>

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
                <Btn onClick={() => handlePackagePurchase(p.id)} className="w-full" variant={p.recommended ? 'primary' : 'ghost'}>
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
              <Btn onClick={handleSaasConsult}>咨询订阅详情</Btn>
            </div>
          </div>
        </div>
      </Section>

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
              <Btn onClick={handlePrivateConsult} className="w-full">联系我们</Btn>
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

      <section className="dg-desk dg-desk-grid">
        <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-16 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>不确定选哪一档</h2>
            <p className="dg-body mt-3 max-w-[540px]">
              先用免费额度跑三张自己的材料，再按模态与月量选套餐；量大或不允许出域的，直接走私有化。
            </p>
          </div>
          <div className="flex gap-3">
            <Btn to="/free-detect" variant="invert">立即免费检测</Btn>
            <Btn to="/enterprise-consult" variant="outline-invert">咨询企业方案</Btn>
          </div>
        </div>
      </section>
    </PublicShell>
  );
}
