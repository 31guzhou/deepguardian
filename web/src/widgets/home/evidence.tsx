import { Btn, Section, SectionHead } from '../../design/ui';
import originalImg from '../../assets/original.webp';
import overlayImg from '../../assets/deep_overlay.webp';
import linesImg from '../../assets/trad_lines.webp';
import heatImg from '../../assets/deep_heatmap.webp';

const SCENE = [
  { t: '金融与保险', d: '财务复核、票据核验、理赔照片。结论直接落到审批意见：是否拦截、是否转人工、依据是什么。', k: ['发票金额改写', '流水截图拼接', '理赔照片重绘'] },
  { t: '内容平台审核', d: '把“可疑 / 不可疑”的二值判断升级为可疑区域 + 判定依据，人工只复核机器标出的那几处。', k: ['UGC 图文不符', 'AI 生成配图', '二次传播压缩图'] },
  { t: '司法与电子存证', d: '取证过程可回放：谁、何时、对哪份材料、用什么通道、得到什么分数，全部落在报告里。', k: ['证据截图质证', '电子合同影像', '鉴定意见辅助'] },
];

export default function HomeEvidence() {
  return (
    <>
      {/* 证据：真实任务输出 */}
      <Section tone="surface">
        <SectionHead
          title="六件套证据，一屏可复核"
          lead="下面是真实任务（219cb3f1）经真实接口返回的证据图，未做美化：原始材料、区域叠加、风险热力图、匹配线图。"
          aside={<span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>TASK 219cb3f1</span>}
        />
        <div className="grid grid-cols-2 gap-px md:grid-cols-4" style={{ background: 'var(--dg-line)' }}>
          {[
            { src: originalImg, t: '01 原始材料', n: 'original' },
            { src: overlayImg, t: '02 区域叠加', n: 'deep_overlay' },
            { src: heatImg, t: '03 风险热力图', n: 'deep_heatmap' },
            { src: linesImg, t: '04 匹配线图', n: 'trad_lines' },
          ].map((g) => (
            <figure key={g.t} style={{ background: 'var(--dg-c-fff)' }}>
              <img src={g.src} alt={g.t} className="dg-shot-img" style={{ aspectRatio: '6 / 5' }} />
              <figcaption className="flex items-center justify-between px-3.5 py-2.5 border-t" style={{ borderColor: 'var(--dg-line)' }}>
                <span className="text-[12px]" style={{ color: 'var(--dg-ink-2)' }}>{g.t}</span>
                <span className="dg-num text-[10px]" style={{ color: 'var(--dg-ink-3)' }}>{g.n}</span>
              </figcaption>
            </figure>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className="dg-small">另两件套（深度掩膜、簇掩膜）为二值图，报告页按需加载。</p>
          <Btn to="/report-detail?report_id=c1ec7475-e041-4124-9404-32ab11b20757" variant="ghost" size="sm">打开这份报告</Btn>
        </div>
      </Section>

      {/* 场景 */}
      <Section>
        <SectionHead title="三类场景，同一套证据语言" lead="金融与保险是主场景；内容平台与司法存证是外溢与辅助场景。三处结论的责任人不同，证据结构相同。" />
        <div className="grid gap-10 md:grid-cols-3">
          {SCENE.map((s, i) => (
            <div key={s.t} className="border-t pt-6" style={{ borderColor: 'var(--dg-ink)' }}>
              <div className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>场景 0{i + 1}</div>
              <h3 className="dg-h3 mt-3">{s.t}</h3>
              <p className="dg-body mt-2.5 text-[13.5px]">{s.d}</p>
              <div className="mt-5 flex flex-wrap gap-1.5">
                {s.k.map((k) => (
                  <span key={k} className="dg-pill dg-pill--muted">{k}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Section>
    </>
  );
}