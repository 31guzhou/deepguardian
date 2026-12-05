import { Btn } from '../../design/ui';

export default function SolutionHero() {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap py-16">
        <p className="dg-label">解决方案 / SOLUTIONS</p>
        <h1 className="dg-display mt-5" style={{ maxWidth: 860 }}>
          同一套判定语言，
          <br />
          <em>落到四种签批场景</em>
        </h1>
        <p className="dg-lede mt-6 max-w-[620px]">
          司法、金融、内容平台、企业风控，看的材料不同、签批的人不同，但结论的结构相同：
          改在哪、凭什么、谁在何时判的。换场景不换证据语言。
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <Btn to="/free-detect">先跑一次免费检测</Btn>
          <Btn to="/enterprise-consult" variant="ghost">企业接入</Btn>
        </div>
      </div>
    </section>
  );
}