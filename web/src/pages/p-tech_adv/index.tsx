import { PublicShell } from '../../components/AppShell';
import TechAdvArchitecture from '../../widgets/tech-adv/architecture';
import TechAdvDualChannel from '../../widgets/tech-adv/dual-channel';
import TechAdvCraf from '../../widgets/tech-adv/craf';
import TechAdvEvidenceReport from '../../widgets/tech-adv/evidence-report';
import TechAdvEvaluation from '../../widgets/tech-adv/evaluation';
import TechAdvBoundary from '../../widgets/tech-adv/boundary';
import TechAdvDifferentiation from '../../widgets/tech-adv/differentiation';

const ANCHORS = [
  ['arch', '总体架构'],
  ['dual', '双通道与仲裁'],
  ['craf', 'CRAF 三源'],
  ['evidence', '证据与报告'],
  ['eval', '实测与评测'],
  ['limit', '能力边界'],
] as const;

export default function TechAdvPage() {
  return (
    <PublicShell>
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap py-14">
          <p className="dg-label">技术优势</p>
          <h1 className="dg-display mt-4 text-[40px] leading-[1.15]" style={{ maxWidth: 880 }}>证据先行：两路取证、三源融合、四段裁决</h1>
          <p className="dg-body mt-4 max-w-2xl">
            这套系统不靠一个模型的一次判断。取证与裁决被拆成可观测的段落，每段留下可读中间量，
            因此结论能被复核、被质疑、被回放——这也是它在金融与司法场景里能用的前提。
          </p>
        </div>
      </section>

      <nav
        className="dg-noprint sticky z-30 border-b bg-white/95 backdrop-blur"
        style={{ top: 'var(--dg-nav-h)', borderColor: 'var(--dg-line)' }}
      >
        <div className="dg-wrap flex gap-6 overflow-x-auto py-3">
          {ANCHORS.map(([id, label]) => (
            <a key={id} href={'#' + id} className="whitespace-nowrap text-[13px]" style={{ color: 'var(--dg-ink-3)' }}>
              {label}
            </a>
          ))}
        </div>
      </nav>

      <TechAdvArchitecture />
      <TechAdvDualChannel />
      <TechAdvCraf />
      <TechAdvEvidenceReport />
      <TechAdvEvaluation />
      <TechAdvBoundary />
      <TechAdvDifferentiation />
    </PublicShell>
  );
}