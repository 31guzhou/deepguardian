import { Btn } from '../../design/ui';

export default function ConsultHero() {
  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
      <div className="dg-wrap py-12">
        <p className="dg-label">智能咨询 / CONSULT</p>
        <h1 className="dg-display mt-4" style={{ maxWidth: 820, fontSize: 48, lineHeight: 1.1 }}>
          先问清楚，<em>再决定信不信</em>
        </h1>
        <p className="dg-lede mt-5 max-w-[620px]">
          问检测口径、问模态边界、问怎么防骗。助手会把问题拆开解释；但判定结论只认检测接口，
          不认对话——这一点写在右侧的边界里。
        </p>
        <div className="mt-7 flex flex-wrap items-center gap-3">
          <Btn to="/free-detect">直接去检测</Btn>
          <Btn to="/api-doc" variant="ghost">看接口契约</Btn>
        </div>
      </div>
    </section>
  );
}