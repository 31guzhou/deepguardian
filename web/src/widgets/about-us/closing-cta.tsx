import { Btn } from '../../design/ui';

export default function AboutClosingCta() {
  return (
    <section className="dg-desk dg-desk-grid">
      <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-16 md:flex-row md:items-center">
        <div>
          <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>信不信，跑一次就知道</h2>
          <p className="dg-body mt-3 max-w-[540px]">
            拿一张自己的材料试；判定、位置、依据、存证四件事会一起回来，对不对可以当场看。
          </p>
        </div>
        <div className="flex gap-3">
          <Btn to="/free-detect" variant="invert">免费检测</Btn>
          <Btn to="/tech-adv" variant="outline-invert">技术原理</Btn>
        </div>
      </div>
    </section>
  );
}