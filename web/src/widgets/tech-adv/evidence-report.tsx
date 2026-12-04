import { Section, SectionHead } from '../../design/ui';

export default function TechAdvEvidenceReport() {
  return (
    <Section id="evidence" tone="surface">
      <SectionHead
        index="04 证据与报告"
        title="结论、依据、证据，三级展开"
        lead="报告不是一张结论截图：判定横幅、逐条中文依据、六件套证据、通道量化指标、哈希与任务号在同一页面上对得上。"
      />
      <div className="grid gap-4 md:grid-cols-2">
        <div className="dg-card p-5">
          <div className="dg-label mb-3">报告字段</div>
          {[
            ['判定', '真伪结论 + 置信度（三态：篡改 / 建议复核 / 未发现）'],
            ['位置', '边界框、二值掩膜、风险热力图'],
            ['依据', '逐条中文理由 + 命中规则 + 通道分数与分歧度'],
            ['存证', 'sha256 哈希、报告编号、任务号、生成时间'],
          ].map(([k, v]) => (
            <div key={k} className="flex gap-4 border-t py-2.5 text-[13px]" style={{ borderColor: 'var(--dg-line)' }}>
              <span className="w-10 shrink-0" style={{ color: 'var(--dg-ink-3)' }}>{k}</span>
              <span style={{ color: 'var(--dg-ink-2)' }}>{v}</span>
            </div>
          ))}
        </div>
        <div className="dg-card p-5">
          <div className="dg-label mb-3">工程保障</div>
          {[
            ['模型常驻', '双模型单例 + 启动预热，消除逐请求 786MB 权重重载'],
            ['显存调度', 'GPU 全局互斥锁，把并发串行化为可预期排队'],
            ['文件安全', 'UUID 重命名，防同名覆盖与路径拼接'],
            ['请求内闭环', '单请求完成双通道 + 仲裁，证据与结论同源'],
          ].map(([k, v]) => (
            <div key={k} className="flex gap-4 border-t py-2.5 text-[13px]" style={{ borderColor: 'var(--dg-line)' }}>
              <span className="w-16 shrink-0" style={{ color: 'var(--dg-ink-3)' }}>{k}</span>
              <span style={{ color: 'var(--dg-ink-2)' }}>{v}</span>
            </div>
          ))}
        </div>
      </div>
    </Section>
  );
}