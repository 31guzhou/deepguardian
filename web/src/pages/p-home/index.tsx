import { PublicShell } from '../../components/AppShell';
import { Btn, Pill, Section, SectionHead, SpineRow } from '../../design/ui';
import originalImg from '../../assets/original.webp';
import overlayImg from '../../assets/deep_overlay.webp';
import linesImg from '../../assets/trad_lines.webp';
import heatImg from '../../assets/deep_heatmap.webp';

const MODALITY = [
  { m: '图像', api: '/v1/detect/image', out: '判定 · 置信度 · 位置 · 六件套证据', st: '已上线' },
  { m: '视频', api: '/v1/detect/video', out: '判定 · 置信度 · 关键帧证据', st: '基线 · 未标定' },
  { m: '音频', api: '/v1/detect/audio', out: '判定 · 置信度 · 频谱证据', st: '基线 · 未标定' },
  { m: '文本', api: '/v1/detect/text', out: '判定 · 置信度 · 可疑片段', st: '基线 · 未标定' },
  { m: '深度伪造', api: '/v1/detect/deepfake', out: '判定 · 置信度 · 换脸区域', st: '基线 · 未标定' },
  { m: '自定义算法', api: '/v1/algorithm/custom', out: '预留通道契约', st: '未实现 · 501' },
];

const SCENE = [
  { t: '金融与保险', d: '财务复核、票据核验、理赔照片。结论直接落到审批意见：是否拦截、是否转人工、依据是什么。', k: ['发票金额改写', '流水截图拼接', '理赔照片重绘'] },
  { t: '内容平台审核', d: '把“可疑 / 不可疑”的二值判断升级为可疑区域 + 判定依据，人工只复核机器标出的那几处。', k: ['UGC 图文不符', 'AI 生成配图', '二次传播压缩图'] },
  { t: '司法与电子存证', d: '取证过程可回放：谁、何时、对哪份材料、用什么通道、得到什么分数，全部落在报告里。', k: ['证据截图质证', '电子合同影像', '鉴定意见辅助'] },
];

const FOUR = [
  { k: '判断', d: '真伪 + 置信度' },
  { k: '位置', d: '掩膜 · 框 · 热力图' },
  { k: '证据', d: '通道分数 · 分歧度' },
  { k: '记录', d: '依据 · 哈希 · 任务号' },
];

export default function HomePage() {
  const darkHero = new URLSearchParams(window.location.search).get('hero') === 'dark';
  return (
    <PublicShell>
      {/* 首屏 */}
      <section className={(darkHero ? 'dg-desk dg-desk-grid' : 'dg-paper-grid') + ' border-b'} style={{ borderColor: darkHero ? 'var(--dg-desk-line)' : 'var(--dg-line)' }}>
        <div className="dg-wrap grid items-center gap-16 py-16 lg:grid-cols-[minmax(0,1.04fr)_minmax(0,0.96fr)] lg:py-20">
          <div className="dg-rise relative">
            <span className="dg-kicker" style={darkHero ? { color: 'var(--dg-desk-text-2)' } : undefined}>数字材料鉴伪引擎　DEEPGUARDIAN</span>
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
              <Btn to="/free-detect" variant={darkHero ? 'invert' : 'primary'}>拿一张票据试一次</Btn>
              <Btn to="/tech-adv" variant={darkHero ? 'outline-invert' : 'ghost'}>看技术原理</Btn>
            </div>

            <div className="mt-12 grid grid-cols-2 gap-x-8 gap-y-5 border-t pt-6 sm:grid-cols-4" style={{ borderColor: darkHero ? 'var(--dg-desk-line)' : 'var(--dg-line-2)' }}>
              {FOUR.map((f) => (
                <div key={f.k}>
                  <div className="dg-label">{f.k}</div>
                  <div className="mt-1.5 text-[12.5px] leading-snug" style={{ color: darkHero ? 'var(--dg-desk-text-2)' : 'var(--dg-ink-2)' }}>{f.d}</div>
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

              <div className="relative" style={{ background: '#fff', borderRadius: 2 }}>
                <div className="flex items-start justify-between px-4 py-3.5" style={{ background: 'var(--dg-forged-soft)', borderBottom: '1px solid #e6ccc6' }}>
                  <div>
                    <div className="text-[14px] font-semibold" style={{ color: 'var(--dg-forged)' }}>检测到篡改痕迹</div>
                    <div className="dg-num mt-1 text-[10.5px]" style={{ color: '#8a5a52' }}>
                      区域占比 0.041　分支 weighted_fusion　阶段 一致
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="dg-num text-[24px] font-semibold leading-none" style={{ color: 'var(--dg-forged)' }}>1.00</div>
                    <div className="dg-label mt-1" style={{ color: '#8a5a52' }}>置信度</div>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-px" style={{ background: 'var(--dg-line)' }}>
                  {[
                    { src: originalImg, t: '01 原始材料' },
                    { src: overlayImg, t: '03 区域叠加' },
                  ].map((g) => (
                    <div key={g.t} style={{ background: '#fff' }}>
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

      {/* 规格条 */}
      <section className="border-b" style={{ background: 'var(--dg-surface)', borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap grid grid-cols-2 divide-x md:grid-cols-5" style={{ borderColor: 'var(--dg-line)' }}>
          {[
            ['5', '检测模态', '图像 / 视频 / 音频 / 文本 / 深度伪造'],
            ['4', '判定输出', '判断 · 位置 · 证据 · 记录'],
            ['6', '证据件套', '原图 / 掩膜 / 热力图 / 叠加 / 簇 / 匹配线'],
            ['2', '接口入口', '快速检测 / 专业检测'],
            ['本地', '部署形态', 'Web 本地化 · 材料不出域'],
          ].map(([n, t, d]) => (
            <div key={t} className="px-6 py-6 first:pl-0 last:pr-0" style={{ borderColor: 'var(--dg-line)' }}>
              <div className="flex items-baseline gap-2">
                <span className={String(n).length > 1 ? 'text-[17px] font-semibold leading-none' : 'dg-num text-[26px] font-semibold leading-none'}>{n}</span>
                <span className="text-[12.5px] font-medium">{t}</span>
              </div>
              <div className="dg-small mt-2 leading-snug">{d}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 能力矩阵 */}
      <Section tone="surface">
        <SectionHead
          title="五模态检测，一套判定契约"
          lead="每个模态都返回同一种结构：结论、置信度、可定位的证据、可追溯的记录。自定义算法保留通道契约位，尚未实现。"
          aside={<Btn to="/api-doc" variant="ghost" size="sm">API 文档</Btn>}
        />
        <div className="dg-card overflow-hidden">
          <table className="dg-table">
            <thead>
              <tr>
                <th>模态</th>
                <th>入口</th>
                <th>返回</th>
                <th>状态</th>
              </tr>
            </thead>
            <tbody>
              {MODALITY.map((x) => (
                <tr key={x.m}>
                  <td className="font-medium">{x.m}</td>
                  <td className="dg-num text-[12px]" style={{ color: 'var(--dg-ink-2)' }}>{x.api}</td>
                  <td style={{ color: 'var(--dg-ink-2)' }}>{x.out}</td>
                  <td>
                    <Pill tone={x.st === '已上线' ? 'clear' : x.st === '未实现 · 501' ? 'muted' : 'suspect'}>{x.st}</Pill>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      {/* 口径数字 */}
      <section className="border-y" style={{ background: 'var(--dg-surface-2)', borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap grid gap-10 py-14 md:grid-cols-3">
          {[
            ['10', '万+', '平台累计处理业务', '平台级口径 · 合作方千载系统四类业务流程，非本作品单点实测'],
            ['42', '%', '财务复核效率提升', '平台级口径 · 合作方验证批次，见申报材料 2.3.2'],
            ['0.906', '', '仲裁融合 F1（MICC-F600）', '平台自测口径；论文协议口径见技术优势页'],
          ].map(([v, u, t, n]) => (
            <div key={t} className="border-l pl-6" style={{ borderColor: 'var(--dg-line-2)' }}>
              <div className="flex items-baseline gap-1.5">
                <span className="dg-num text-[46px] font-semibold leading-none tracking-[-0.03em]">{v}</span>
                {u ? <span className="dg-num text-[15px]" style={{ color: 'var(--dg-ink-3)' }}>{u}</span> : null}
              </div>
              <div className="mt-3 text-[13.5px] font-medium">{t}</div>
              <div className="dg-small mt-1.5">{n}</div>
            </div>
          ))}
        </div>
      </section>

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
              <div style={{ background: '#fff', padding: 14 }}>
                <div className="dg-label">通道 A</div>
                <div className="mt-1 text-[13.5px] font-medium">深度通道</div>
                <div className="dg-small mt-1">MVSS-Net + ResFCN 加权融合</div>
              </div>
              <div style={{ background: '#fff', padding: 14 }}>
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
            <figure key={g.t} style={{ background: '#fff' }}>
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
