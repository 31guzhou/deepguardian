import { Btn, Section, SectionHead } from '../../design/ui';

const CONTACTS = [
  { t: '企业咨询表单', d: '填写企业信息、咨询类型与月检测量，提交后 24 小时内对接。', to: '/enterprise-consult', b: '填写表单' },
  { t: '免费检测', d: '不需要账号即可跑一次，先确认材料类型与判定口径。', to: '/free-detect', b: '立即检测' },
  { t: 'API 文档', d: '五模态接口、返回字段与错误码；集成前先对契约。', to: '/api-doc', b: '看接口' },
];

export default function AboutContact() {
  return (
    <Section tone="band">
      <SectionHead
        index="06 联系"
        title="三条入口，都有记录"
        lead="对接口径固定：需求走表单，试用走免费检测，集成先看契约。三条入口都留痕，便于回查与交接。"
      />
      <div className="grid gap-px md:grid-cols-3" style={{ background: 'var(--dg-line)' }}>
        {CONTACTS.map((c) => (
          <div key={c.t} className="p-6" style={{ background: 'var(--dg-surface)' }}>
            <div className="text-[14px] font-medium">{c.t}</div>
            <p className="dg-small mt-2">{c.d}</p>
            <div className="mt-5">
              <Btn to={c.to} variant="ghost" size="sm">{c.b}</Btn>
            </div>
          </div>
        ))}
      </div>
      <p className="dg-small mt-4">
        页面不公布电话与邮箱：商务与司法对接统一走企业咨询表单，便于工单留痕与责任对应。
      </p>
    </Section>
  );
}