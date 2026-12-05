import { Btn } from '../../design/ui';

export default function PricingClosingCta() {
  return (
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
  );
}