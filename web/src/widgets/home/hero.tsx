import { Btn } from '../../design/ui';
import originalImg from '../../assets/original.webp';
import overlayImg from '../../assets/deep_overlay.webp';

interface HomeHeroProps {
  dark: boolean;
}

const FOUR = [
  { k: '判断', d: '真伪 + 置信度' },
  { k: '位置', d: '掩膜 · 框 · 热力图' },
  { k: '证据', d: '通道分数 · 分歧度' },
  { k: '记录', d: '依据 · 哈希 · 任务号' },
];

export default function HomeHero({ dark }: HomeHeroProps) {
  return (
    <section className={(dark ? 'dg-desk dg-desk-grid' : 'dg-paper-grid') + ' border-b'} style={{ borderColor: dark ? 'var(--dg-desk-line)' : 'var(--dg-line)' }}>
      <div className="dg-wrap grid items-center gap-16 py-16 lg:grid-cols-[minmax(0,1.04fr)_minmax(0,0.96fr)] lg:py-20">
        <div className="dg-rise relative">
          <span className="dg-kicker" style={dark ? { color: 'var(--dg-desk-text-2)' } : undefined}>数字材料鉴伪引擎　DEEPGUARDIAN</span>
          <h1 className="dg-display mt-6">
            这份材料，
            <br />
            <em>有没有被改过</em>
          </h1>
          <p className="dg-lede mt-7 max-w-[520px]">
            一次判定交回四件事：判断、位置、证据、记录。
            结论不是“模型说它假”，而是“哪一处改动、凭什么判定、谁在何时判的”。
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <Btn to="/free-detect" variant={dark ? 'invert' : 'primary'}>拿一张票据试一次</Btn>
            <Btn to="/tech-adv" variant={dark ? 'outline-invert' : 'ghost'}>看技术原理</Btn>
          </div>

          <div className="mt-12 grid grid-cols-2 gap-x-8 gap-y-5 border-t pt-6 sm:grid-cols-4" style={{ borderColor: dark ? 'var(--dg-desk-line)' : 'var(--dg-line-2)' }}>
            {FOUR.map((f) => (
              <div key={f.k}>
                <div className="dg-label">{f.k}</div>
                <div className="mt-1.5 text-[12.5px] leading-snug" style={{ color: dark ? 'var(--dg-desk-text-2)' : 'var(--dg-ink-2)' }}>{f.d}</div>
              </div>
            ))}
          </div>
        </div>

        {/* 鉴定报告产品图：真实接口返回 + 真实证据图 */}
        <div className="dg-rise-2 dg-shot">
          <div className="dg-shot-frame dg-desk-grid">
            <div className="relative mb-3 flex items-center justify-between">
              <span className="dg-label" style={{ color: 'var(--dg-desk-text-2)' }}>鉴定报告　REPORT</span>
              <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>c1ec7475 · 图像</span>
            </div>

            <div className="relative" style={{ background: 'var(--dg-c-fff)', borderRadius: 2 }}>
              <div className="flex items-start justify-between px-4 py-3.5" style={{ background: 'var(--dg-forged-soft)', borderBottom: '1px solid var(--dg-c-e6ccc6)' }}>
                <div>
                  <div className="text-[14px] font-semibold" style={{ color: 'var(--dg-forged)' }}>检测到篡改痕迹</div>
                  <div className="dg-num mt-1 text-[10.5px]" style={{ color: 'var(--dg-c-8a5a52)' }}>
                    区域占比 0.041　分支 weighted_fusion　阶段 一致
                  </div>
                </div>
                <div className="text-right">
                  <div className="dg-num text-[24px] font-semibold leading-none" style={{ color: 'var(--dg-forged)' }}>1.00</div>
                  <div className="dg-label mt-1" style={{ color: 'var(--dg-c-8a5a52)' }}>置信度</div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-px" style={{ background: 'var(--dg-line)' }}>
                {[
                  { src: originalImg, t: '01 原始材料' },
                  { src: overlayImg, t: '03 区域叠加' },
                ].map((g) => (
                  <div key={g.t} style={{ background: 'var(--dg-c-fff)' }}>
                    <img src={g.src} alt={g.t} className="dg-shot-img" style={{ aspectRatio: '4 / 3' }} />
                    <div className="flex items-center justify-between px-3 py-1.5">
                      <span className="dg-num text-[10px]" style={{ color: 'var(--dg-ink-3)' }}>{g.t}</span>
                      <span className="dg-num text-[10px]" style={{ color: 'var(--dg-ink-3)' }}>evidence</span>
                    </div>
                  </div>
                ))}
              </div>

              <div className="px-4 py-3">
                {[
                  ['dense 深度', 0.418],
                  ['sparse 传统', 0.801],
                  ['block 块级', 0.38],
                ].map(([l, v]) => (
                  <div key={String(l)} className="mb-2 flex items-center gap-3 last:mb-0">
                    <span className="w-[86px] shrink-0 text-[11px]" style={{ color: 'var(--dg-ink-2)' }}>{l}</span>
                    <div className="dg-bar dg-bar--tau flex-1" style={{ ['--tau' as string]: '50%' }}>
                      <i style={{ width: (Number(v) * 100).toFixed(1) + '%' }} />
                    </div>
                    <span className="dg-num w-[38px] text-right text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{Number(v).toFixed(3)}</span>
                  </div>
                ))}
              </div>

              <div className="dg-num flex items-center justify-between border-t px-4 py-2 text-[10px]" style={{ borderColor: 'var(--dg-line)', color: 'var(--dg-ink-3)' }}>
                <span>sha256 8f3c…a91d</span>
                <span>2026-11-30T00:35:22</span>
              </div>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-baseline justify-between gap-2 px-1">
            <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
              图 1　鉴定报告 · 真实接口返回（示例样本）
            </span>
            <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
              六件套证据 · 单请求返回
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}