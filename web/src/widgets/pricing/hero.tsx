import { Btn } from '../../design/ui';

export default function PricingHero() {
  return (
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
  );
}