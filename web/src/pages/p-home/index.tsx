import { PublicShell } from '../../components/AppShell';
import { Btn } from '../../design/ui';
import HomeHero from '../../widgets/home/hero';
import HomeCapability from '../../widgets/home/capability';
import HomeTechnology from '../../widgets/home/technology';
import HomeEvidence from '../../widgets/home/evidence';

export default function HomePage() {
  const darkHero = new URLSearchParams(window.location.search).get('hero') === 'dark';
  return (
    <PublicShell>
      {/* 首屏 */}
      <HomeHero dark={darkHero} />

      {/* 规格条 + 能力矩阵 + 口径数字 */}
      <HomeCapability />

      {/* 能力 01 双通道 + 能力 02 CRAF */}
      <HomeTechnology />

      {/* 证据 + 场景 */}
      <HomeEvidence />

      {/* CTA */}
      <section className="dg-desk dg-desk-grid">
        <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-16 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>先拿一张票据试一次</h2>
            <p className="dg-body mt-3 max-w-[520px]">
              上传后返回判定、位置、证据与记录；材料不出域，登录后可回看历史任务与报告。
            </p>
          </div>
          <div className="flex gap-3">
            <Btn to="/free-detect" variant="invert">开始检测</Btn>
            <Btn to="/enterprise-consult" variant="outline-invert">企业接入</Btn>
          </div>
        </div>
        <div className="dg-wrap pb-12">
          <div className="border-t pt-6" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <p className="text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              页面呈现的指标全部来自当次推理或已落盘的评测结果；阈值尚未完成生产标定（calibrated=false），
              视频 / 音频 / 文本 / 深度伪造为基线实现，自定义算法与 PDF 导出仍未实现。
            </p>
          </div>
        </div>
      </section>
    </PublicShell>
  );
}