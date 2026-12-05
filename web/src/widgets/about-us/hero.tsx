import { Btn } from '../../design/ui';

export default function AboutHero() {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap py-16">
        <p className="dg-label">关于我们 / ABOUT</p>
        <h1 className="dg-display mt-5" style={{ maxWidth: 880 }}>
          能证明的写在页面上，
          <br />
          <em>不能证明的不写</em>
        </h1>
        <p className="dg-lede mt-6 max-w-[640px]">
          DeepGuardian 是数字材料智能鉴伪引擎：把“这份材料有没有被改过”拆成判定、位置、依据、存证四件事，
          每一件都留下可复核的记录。团队由取证算法、推理工程、平台前端与场景验证四段分工组成。
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <Btn to="/free-detect">跑一次免费检测</Btn>
          <Btn to="/tech-adv" variant="ghost">看技术原理</Btn>
        </div>
      </div>
    </section>
  );
}