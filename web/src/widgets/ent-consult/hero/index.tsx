export default function EnterpriseConsultHero() {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap py-14">
        <p className="dg-label">企业接入 / ENTERPRISE</p>
        <h1 className="dg-display mt-5" style={{ maxWidth: 840, fontSize: 52, lineHeight: 1.1 }}>
          把你的场景写清楚，
          <br />
          <em>我们按边界给方案</em>
        </h1>
        <p className="dg-lede mt-6 max-w-[640px]">
          模态范围、月检测量、是否允许材料出域——这三件事决定了方案是走接口、走套餐还是走私有化。
          表单里写清楚，对接会短很多。
        </p>
        <div className="mt-9 grid gap-6 border-t pt-6 sm:grid-cols-3" style={{ borderColor: 'var(--dg-line-2)' }}>
          {[
            ['24', '小时内响应', '提交后进入商务队列'],
            ['5', '类咨询类型', 'API / 定制 / SaaS / 私有化 / 其他'],
            ['本地', '材料不出域', '私有化部署可选，材料留在内网'],
          ].map(([v, t, d]) => (
            <div key={t} className="flex items-baseline gap-3">
              <span className="dg-num text-[22px] font-semibold leading-none">{v}</span>
              <span className="text-[12.5px] font-medium">{t}</span>
              <span className="dg-small ml-auto hidden text-right sm:block">{d}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}