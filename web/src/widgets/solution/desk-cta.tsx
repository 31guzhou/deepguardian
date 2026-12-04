import { Btn } from '../../design/ui';

export default function SolutionDeskCta() {
  return (
    <section className="dg-desk dg-desk-grid">
      <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-16 md:flex-row md:items-center">
        <div>
          <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>先看你的材料长什么样</h2>
          <p className="dg-body mt-3 max-w-[540px]">
            免费检测返回判定、位置与证据预览；确认口径合适，再谈批量、接口或私有化。
          </p>
        </div>
        <div className="flex gap-3">
          <Btn to="/free-detect" variant="invert">免费检测</Btn>
          <Btn to="/enterprise-consult" variant="outline-invert">企业接入</Btn>
        </div>
      </div>
    </section>
  );
}