import { Section, SectionHead } from '../../design/ui';

const ROLES = [
  {
    t: '取证算法',
    d: '六个算子（K1–K6）与双通道取证；稀疏、稠密、块级三源在证据层融合。',
    k: '课题组自有成果 · 无外部算法依赖',
  },
  {
    t: '推理工程',
    d: 'Python + Flask 推理服务、GPU 全局互斥、模型常驻单例、任务与存证落盘。',
    k: '推理链路 · 单请求内闭环',
  },
  {
    t: '平台与前端',
    d: '两套界面语言：A 鉴真档案（纸面）与 B 取证台（深色），REST 契约与报告页同源。',
    k: 'React 19 + Vite · Node 网关',
  },
  {
    t: '场景验证',
    d: '司法、金融、内容平台、企业四类场景的复核流程对齐与口径确认。',
    k: '合作方验证批次 · 平台级口径',
  },
];

export default function AboutRoles() {
  return (
    <Section>
      <SectionHead
        index="03 分工"
        title="四段分工，接口在人之间也在系统之间"
        lead="算法出证据、工程保证可跑、平台保证可读、场景保证口径对得上。四段交付物都能在仓库里找到对应位置。"
        aside={<span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>不列具名成员 · 未获授权不展示个人信息</span>}
      />
      <div className="grid gap-px md:grid-cols-2 lg:grid-cols-4" style={{ background: 'var(--dg-line)' }}>
        {ROLES.map((r) => (
          <div key={r.t} className="flex flex-col justify-between p-6" style={{ background: 'var(--dg-surface)' }}>
            <div>
              <h3 className="text-[14.5px] font-semibold">{r.t}</h3>
              <p className="dg-small mt-2">{r.d}</p>
            </div>
            <div className="dg-num mt-5 border-t pt-3 text-[10.5px]" style={{ borderColor: 'var(--dg-line)', color: 'var(--dg-ink-3)' }}>
              {r.k}
            </div>
          </div>
        ))}
      </div>
    </Section>
  );
}