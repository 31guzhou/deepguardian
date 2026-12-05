import { Btn, Section, SectionHead } from '../../../design/ui';

export default function EnterpriseConsultOtherEntries() {
  return (
    <>
      <Section tone="surface">
        <SectionHead
          index="其他入口"
          title="不想填表，先自己看"
          lead="三条入口都能直接验证一件事：这套引擎返回的东西，是否匹配你手上的材料。"
        />
        <div className="grid gap-px md:grid-cols-3" style={{ background: 'var(--dg-line)' }}>
          {[
            { t: '免费检测', d: '上传一张图或一段文本，先看判定与证据预览。', to: '/free-detect', b: '立即检测' },
            { t: 'API 文档', d: '五模态接口、返回字段与错误码，集成前先对契约。', to: '/api-doc', b: '看接口' },
            { t: '定价', d: '免费额度、按量单价、套餐与私有化报价口径。', to: '/pricing', b: '看价格' },
          ].map((c) => (
            <div key={c.t} className="p-6" style={{ background: 'var(--dg-surface)' }}>
              <div className="text-[14px] font-medium">{c.t}</div>
              <p className="dg-small mt-2">{c.d}</p>
              <div className="mt-5">
                <Btn to={c.to} variant="ghost" size="sm">{c.b}</Btn>
              </div>
            </div>
          ))}
        </div>
      </Section>

      <section className="dg-desk dg-desk-grid">
        <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-14 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>司法场景请直接进工作台</h2>
            <p className="dg-body mt-3 max-w-[540px]">
              多文件证据、报告页与异议处理在取证台里；企业侧只需要一个 REST 入口。
            </p>
          </div>
          <div className="flex gap-3">
            <Btn to="/judicial-detect" variant="invert">司法检测</Btn>
            <Btn to="/api-doc" variant="outline-invert">接口契约</Btn>
          </div>
        </div>
      </section>
    </>
  );
}