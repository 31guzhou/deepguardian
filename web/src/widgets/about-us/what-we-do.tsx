import { Section, SectionHead } from '../../design/ui';

const FLOW = [
  ['材料进入', '原始文件按 UUID 重命名落盘，计算摘要'],
  ['双路取证', '深度通道量区域统计偏离；传统通道量同源内容重复'],
  ['证据级仲裁', '按匹配对密度分配权重，分歧按三段规则裁决'],
  ['产物落地', '判定、依据、六件套证据、哈希与任务号同一份记录'],
];

export default function AboutWhatWeDo() {
  return (
    <Section>
      <SectionHead
        index="01 我们在做什么"
        title="不做“AI 说它假”，做“哪一处被改过”"
        lead="社会不缺又一个二值判断，缺的是能把结论钉在材料某个位置上的证据。"
      />
      <div className="grid gap-14 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
        <div className="max-w-[620px]">
          <p className="dg-body">
            数字材料的争议通常不在“内容对不对”，而在“原件是不是这份”。一份票据、一段通话、一张理赔照片被改过之后，
            版面、语序、语义都可能保持完好，只有像素与压缩痕迹会留下差异。
          </p>
          <p className="dg-body mt-4">
            所以我们把问题拆成两半：取证负责找出差异并定位到区域，裁决负责在多路证据之间给出可读的结论。
            两半之间不靠“模型置信度高”来衔接，而靠分数、权重、分歧度这些能量出来的量。
          </p>
          <p className="dg-body mt-4">
            落到界面上就是两套语言：对外是 A 鉴真档案，冷纸白底、细线、结论用判词色；
            对内是 B 取证台，近黑底、琥珀单色，证据图在深底上读得清。同一份数据，两种阅读姿势。
          </p>
          <div className="mt-8 border-t pt-5" style={{ borderColor: 'var(--dg-line-2)' }}>
            <p className="dg-small">
              边界同样写出来：阈值未完成生产标定（calibrated = false），视频 / 音频 / 文本 / 深度伪造为基线实现，
              自定义算法与 PDF 导出未实现 · 501。
            </p>
          </div>
        </div>
        <div>
          <div className="dg-label">一条结论怎么来的</div>
          <div className="mt-3 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
            {FLOW.map(([k, v], i) => (
              <div key={k} className="border-b py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
                <div className="flex items-baseline gap-3">
                  <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{String(i + 1).padStart(2, '0')}</span>
                  <span className="text-[13.5px] font-medium">{k}</span>
                </div>
                <p className="dg-small mt-1 pl-[26px]">{v}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Section>
  );
}