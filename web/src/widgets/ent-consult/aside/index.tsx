import { Honesty } from '../../../design/ui';

export default function EnterpriseConsultAside() {
  return (
    <aside>
      <div className="dg-label">提交之后</div>
      <div className="mt-3 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
        {[
          ['进入队列', '按咨询类型分派给对应方向的商务或技术对接人'],
          ['24 小时内回联', '确认模态范围与量级，必要时先约一次材料试用'],
          ['给出方案', '接口 / 套餐 / SaaS / 私有化四条线里选一条，附边界说明'],
        ].map(([k, v]) => (
          <div key={k} className="border-b py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
            <div className="text-[13.5px] font-medium">{k}</div>
            <p className="dg-small mt-1">{v}</p>
          </div>
        ))}
      </div>

      <div className="dg-label mt-9">建议提前准备</div>
      <ul className="mt-3 space-y-2.5 text-[13px]">
        {[
          '两到三份可公开的材料样例（脱敏）',
          '月检测量的量级与峰值并发',
          '材料是否允许出域、是否可连外网',
          '要对接的既有系统（审批流 / 工单 / 内容安全平台）',
        ].map((t) => (
          <li key={t} className="flex gap-2.5">
            <span style={{ color: 'var(--dg-ink-3)' }}>—</span>
            <span style={{ color: 'var(--dg-ink-2)' }}>{t}</span>
          </li>
        ))}
      </ul>

      <div className="mt-9">
        <Honesty>
          本页表单当前只做前端校验与提交态演示，工单接口与回执尚未接入（未实现 · 501）；“提交成功”不代表已落库。
          正式接入前，请通过页面下方的免费检测与接口文档确认口径。
        </Honesty>
      </div>
    </aside>
  );
}