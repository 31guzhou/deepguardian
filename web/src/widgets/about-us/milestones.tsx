import { Section, SectionHead } from '../../design/ui';

const MILESTONES = [
  {
    m: '取证与裁决内核',
    d: '双通道取证 + 证据级仲裁 + CRAF 三源四段（S → R → A → D）',
    st: '达成',
    ev: '单元测试；逐图结果落盘',
  },
  {
    m: '接口与存证',
    d: '五模态 REST 接口、哈希存证、报告编号与任务号',
    st: '达成 · 真存储待核查',
    ev: '验收记录 M5',
  },
  {
    m: '前端接真',
    d: '七页接真，历史表与统计改读接口；假数据项逐条清零',
    st: '达成 · 源码级',
    ev: 'verify_no_fake.mjs 9/9 全 0',
  },
  {
    m: '界面 v2',
    d: 'A 鉴真档案 / B 取证台两套语言，共享令牌与组件',
    st: '基线达成 · 余页迁移中',
    ev: 'DESIGN.md §6 页面映射',
  },
  {
    m: '真实推理性能与阈值标定',
    d: 'P50 / P95、8 GB 显存串行化、留出集标定',
    st: '未达成',
    ev: '写在技术优势页的能力边界',
  },
];

export default function AboutMilestones() {
  return (
    <Section tone="surface">
      <SectionHead
        index="04 里程碑"
        title="做成了什么，还差什么"
        lead="里程碑按可核查的产物记，不按宣传口径记；未达成的项留在表里，技术页有对应的能力边界。"
      />
      <div className="dg-card overflow-x-auto">
        <table className="dg-table">
          <thead>
            <tr>
              <th>里程碑</th>
              <th>内容</th>
              <th>状态</th>
              <th>依据</th>
            </tr>
          </thead>
          <tbody>
            {MILESTONES.map((m) => (
              <tr key={m.m}>
                <td className="font-medium whitespace-nowrap">{m.m}</td>
                <td style={{ color: 'var(--dg-ink-2)' }}>{m.d}</td>
                <td>
                  <span className="dg-label">{m.st}</span>
                </td>
                <td style={{ color: 'var(--dg-ink-3)' }}>{m.ev}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="dg-small mt-3">
        2026-11-29 五模态接真与七页接真；2026-11-30 界面 v2 基线。真实推理性能（P50 / P95）因本机无 GPU 环境未测，
        在技术优势页列为缺口。
      </p>
    </Section>
  );
}