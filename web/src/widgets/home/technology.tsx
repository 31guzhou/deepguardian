import { Btn, Section, SpineRow } from '../../design/ui';

export default function HomeTechnology() {
  return (
    <>
      {/* 能力 01 双通道 */}
      <Section>
        <div className="grid items-start gap-14 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
          <div>
            <div className="dg-kicker">能力 01 / 双通道取证</div>
            <h2 className="dg-h2 mt-5">两路互不重合的证据，在证据级汇合</h2>
            <p className="dg-body mt-5 max-w-[520px]">
              深度通道度量“区域统计异常”，传统通道度量“同源内容重复”。两路各自动作、各自出证据，只在仲裁层按匹配对密度分配权重：
              密度不足时通道被锚定保留，密度足够时直接进入并集，产生分歧时按三段规则裁决。
            </p>
            <ul className="mt-7 space-y-2.5 text-[13.5px]">
              {['两路证据各自序列化，互不拆表，可逐类核验', '每路带耗时字段，瓶颈位置可定位', '同一输入恒定输出（作品级仲裁为确定性规则）'].map((t) => (
                <li key={t} className="flex gap-3">
                  <span style={{ color: 'var(--dg-ink-3)' }}>—</span>
                  <span style={{ color: 'var(--dg-ink-2)' }}>{t}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="dg-crop dg-card p-6" style={{ color: 'var(--dg-ink-3)' }}>
            <div className="grid grid-cols-2 gap-px" style={{ background: 'var(--dg-line)' }}>
              <div style={{ background: 'var(--dg-c-fff)', padding: 14 }}>
                <div className="dg-label">通道 A</div>
                <div className="mt-1 text-[13.5px] font-medium">深度通道</div>
                <div className="dg-small mt-1">MVSS-Net + ResFCN 加权融合</div>
              </div>
              <div style={{ background: 'var(--dg-c-fff)', padding: 14 }}>
                <div className="dg-label">通道 B</div>
                <div className="mt-1 text-[13.5px] font-medium">传统通道</div>
                <div className="dg-small mt-1">TS + VCS 稀疏匹配与谱聚类</div>
              </div>
            </div>
            <div className="dg-spine mt-6">
              <SpineRow mark="S" title="支撑度" value="0.80" note="同源内容重复强度（匹配对密度 / 像素占比）" on />
              <SpineRow mark="R" title="残差" value="0.42" note="区域统计偏离强度（深度掩膜）" on />
              <SpineRow mark="A" title="聚合" value="w = 0.27" note="权重随证据密度自适应：w < τ 锚定，w ≥ τ 直接并集" on />
              <SpineRow mark="D" title="判定" value="一致" note="分歧度 0.38 未越段，输出加权融合结论" on />
            </div>
            <div className="dg-num mt-2 border-t pt-3 text-[10.5px]" style={{ borderColor: 'var(--dg-line)', color: 'var(--dg-ink-3)' }}>
              图 1　仲裁四段 S → R → A → D
            </div>
          </div>
        </div>
      </Section>

      {/* 能力 02 CRAF：深色取证台 */}
      <section className="dg-desk dg-desk-grid border-y" style={{ borderColor: 'var(--dg-desk-line)' }}>
        <div className="dg-wrap grid items-start gap-14 py-20 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
          <div>
            <div className="dg-kicker" style={{ color: 'var(--dg-desk-text-2)' }}>能力 02 / CRAF 三源融合</div>
            <h2 className="dg-h2 mt-5" style={{ color: 'var(--dg-desk-text)' }}>
              三源取证，
              <br />
              不是一个模型的一次判断
            </h2>
            <p className="dg-body mt-5 max-w-[500px]">
              CRAF 把取证拆成 支撑（S）→ 残差（R）→ 聚合（A）→ 判定（D）四段，每段留下可读的中间量。
              三源来自课题组自研的稀疏核、稠密核、块级 DCT+Q 工作，由锚定噪声或模型统一裁决。
            </p>
            <ul className="mt-7 space-y-2.5 text-[13.5px]">
              {['每源独立评分、独立可解释，冲突不静默吞掉', 'w < τ 的源不剔除，按权重降权并入，避免小证据被吞掉', '阈值未完成生产标定，页面上标 calibrated=false'].map((t) => (
                <li key={t} className="flex gap-3">
                  <span style={{ color: 'var(--dg-desk-accent)' }}>—</span>
                  <span style={{ color: 'var(--dg-desk-text-2)' }}>{t}</span>
                </li>
              ))}
            </ul>
            <div className="mt-8">
              <Btn to="/tech-adv" variant="outline-invert" size="sm">看评测与边界</Btn>
            </div>
          </div>
          <div className="dg-card p-7">
            {[
              ['sparse 稀疏核 K1–K4', 0.801, 'w ≥ τ：直接进入并集'],
              ['dense 稠密核 K5-C / K5-D', 0.418, 'w < τ：锚定，降权并入'],
              ['block 块级 K6（DCT + Q）', 0.38, 'w < τ：锚定，降权并入'],
            ].map(([l, v, n]) => (
              <div key={String(l)} className="mb-6 last:mb-0">
                <div className="mb-2 flex items-baseline justify-between">
                  <span className="text-[13.5px]" style={{ color: 'var(--dg-desk-text)' }}>{l}</span>
                  <span className="dg-num text-[13px]" style={{ color: 'var(--dg-desk-accent)' }}>{Number(v).toFixed(3)}</span>
                </div>
                <div className="dg-bar dg-bar--tau" style={{ ['--tau' as string]: '50%' }}>
                  <i style={{ width: Number(v) * 100 + '%' }} />
                </div>
                <div className="mt-2 text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{n}</div>
              </div>
            ))}
            <div className="mt-2 border-t pt-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
              <div className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                聚合：S = 1 − ∏(1 − s_i^w_i)　·　τ = 0.5　·　calibrated = false
              </div>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}