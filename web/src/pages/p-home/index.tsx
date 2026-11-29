import { PublicShell } from '../../components/AppShell';
import { Btn, Figure, Honesty, Metric, Pill, ScoreBar, Section, SectionHead, SpineRow } from '../../design/ui';

const MODALITY = [
  { m: '图像', api: '/v1/detect/image', out: '判定 · 置信度 · 位置 · 六件套证据', st: '已上线' },
  { m: '视频', api: '/v1/detect/video', out: '判定 · 置信度 · 关键帧证据', st: '基线 · 未标定' },
  { m: '音频', api: '/v1/detect/audio', out: '判定 · 置信度 · 频谱证据', st: '基线 · 未标定' },
  { m: '文本', api: '/v1/detect/text', out: '判定 · 置信度 · 可疑片段', st: '基线 · 未标定' },
  { m: '深度伪造', api: '/v1/detect/deepfake', out: '判定 · 置信度 · 换脸区域', st: '基线 · 未标定' },
  { m: '自定义算法', api: '/v1/algorithm/custom', out: '预留通道契约', st: '未实现 · 501' },
];

const SCENE = [
  {
    t: '金融与保险',
    d: '财务复核、票据核验、理赔照片。结论直接落到审批意见：是否拦截、是否转人工、依据是什么。',
    k: ['发票金额改写', '流水截图拼接', '理赔照片重绘'],
  },
  {
    t: '内容平台审核',
    d: '把“可疑 / 不可疑”的二值判断升级为可疑区域 + 判定依据，人工只复核机器标出的那几处。',
    k: ['UGC 图文不符', 'AI 生成配图', '二次传播压缩图'],
  },
  {
    t: '司法与电子存证',
    d: '取证过程可回放：谁、何时、对哪份材料、用什么通道、得到什么分数，全部落在报告里。',
    k: ['证据截图质证', '电子合同影像', '鉴定意见辅助'],
  },
];

export default function HomePage() {
  return (
    <PublicShell>
      {/* 首屏 */}
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap grid items-start gap-14 py-16 md:grid-cols-[1.05fr_0.95fr] md:py-20">
          <div className="dg-rise">
            <p className="dg-label">图像 · 视频 · 音频 · 文本 · 深度伪造　|　本地化部署 · 材料不出域</p>
            <h1 className="dg-display mt-5">
              这份材料，
              <br />
              有没有被改过
            </h1>
            <p className="dg-body mt-6 max-w-xl text-[15px]">
              DeepGuardian 一次交付四件事：<strong style={{ color: 'var(--dg-ink)' }}>判断</strong>（真伪与置信度）、
              <strong style={{ color: 'var(--dg-ink)' }}>位置</strong>（掩膜与热力图）、
              <strong style={{ color: 'var(--dg-ink)' }}>证据</strong>（各路通道分数与冲突）、
              <strong style={{ color: 'var(--dg-ink)' }}>记录</strong>（判定依据、哈希存证、任务号）。
              结论不是“模型说它假”，而是“哪一处改动、凭什么判定”。
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Btn to="/free-detect">免费检测一张</Btn>
              <Btn to="/tech-adv" variant="ghost">
                看技术原理
              </Btn>
            </div>
            <div className="dg-small mt-6 flex flex-wrap gap-x-6 gap-y-1">
              <span>双通道取证 + 证据级仲裁</span>
              <span>CRAF 三源融合（K1–K6）</span>
              <span>六件套证据与报告留档</span>
            </div>
          </div>

          {/* 首屏右侧：真实接口返回的判定摘要，不是装饰插图 */}
          <div className="dg-rise-2">
            <div className="dg-card">
              <div className="flex items-center justify-between border-b px-5 py-3" style={{ borderColor: 'var(--dg-line)' }}>
                <span className="dg-label">判定摘要</span>
                <span className="dg-label">示例 · 真实接口返回</span>
              </div>
              <div className="border-b px-5 py-4" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-forged-soft)' }}>
                <div className="flex items-center justify-between">
                  <span className="text-[15px] font-semibold" style={{ color: 'var(--dg-forged)' }}>
                    检测到篡改痕迹
                  </span>
                  <Pill tone="forged">置信度 1.00</Pill>
                </div>
                <div className="dg-small mt-1">篡改区域占比 0.041　分支 weighted_fusion　阶段 一致</div>
              </div>
              <div className="space-y-3.5 px-5 py-5">
                <ScoreBar label="dense 深度通道" value={0.418} tau={0.5} note="经锚定：低于 τ=0.5" />
                <ScoreBar label="sparse 复制移动通道" value={0.801} tau={0.5} note="高于 τ，直接进入并集" />
                <ScoreBar label="block 块级通道" value={0.38} tau={0.5} note="经锚定" />
                <div className="dg-spine mt-2 pt-1">
                  <SpineRow mark="S" title="支撑" value="0.80" note="同源内容重复证据" on />
                  <SpineRow mark="R" title="残差" value="0.42" note="区域统计偏离证据" on />
                  <SpineRow mark="A" title="聚合" value="0.27" note="权重 w 随匹配对密度自适应" on />
                  <SpineRow mark="D" title="判定" value="一致" note="通道无分歧，直接输出" on />
                </div>
                <div className="dg-num border-t pt-3 text-[11px]" style={{ borderColor: 'var(--dg-line)', color: 'var(--dg-ink-3)' }}>
                  sha256 8f3c…a91d　task 2026-11-30T00:35:22+08:00
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 能力覆盖 */}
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

      {/* 数字：全部标注口径 */}
      <Section>
        <div className="grid gap-8 md:grid-cols-3">
          <Metric
            value="10"
            unit="万+ 次"
            label="平台累计处理业务"
            note="平台级口径 · 合作方千载系统内四类业务流程，非本作品单点实测"
          />
          <Metric
            value="42"
            unit="%"
            label="财务复核效率提升"
            note="平台级口径 · 合作方验证批次，见申报材料 2.3.2"
          />
          <Metric
            value="0.906"
            unit=""
            label="仲裁融合 F1（MICC-F600）"
            note="平台自测口径；论文协议口径见技术优势页"
          />
        </div>
      </Section>

      {/* 能力一：双通道 */}
      <Section tone="surface">
        <div className="grid items-center gap-12 md:grid-cols-[1fr_1fr]">
          <div>
            <div className="dg-label mb-2">能力 01</div>
            <h2 className="dg-h2">两路互不重合的证据，在证据级汇合</h2>
            <p className="dg-body mt-3">
              深度通道度量“区域统计异常”，传统通道度量“同源内容重复”。两路各自动作、各自出证据，
              只在仲裁层按匹配对密度分配权重：密度不足时通道被锚定保留，密度足够时直接进入并集，
              产生分歧时按三段规则裁决。
            </p>
            <ul className="mt-5 space-y-2 text-[13px]">
              <li>· 两路证据各自序列化，互不拆表，可逐类核验</li>
              <li>· 每路带耗时字段，瓶颈位置可定位</li>
              <li>· 同一输入恒定输出（作品级仲裁为确定性规则）</li>
            </ul>
          </div>
          <Figure caption="双通道 → 证据级仲裁" note="S / R / A / D">
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="dg-card p-3">
                  <div className="text-[13px] font-medium">深度通道</div>
                  <div className="dg-small mt-1">MVSS-Net + ResFCN 加权融合</div>
                </div>
                <div className="dg-card p-3">
                  <div className="text-[13px] font-medium">传统通道</div>
                  <div className="dg-small mt-1">TS + VCS 稀疏匹配与谱聚类</div>
                </div>
              </div>
              <div className="dg-spine">
                <SpineRow mark="S" title="支撑度" value="N_s" note="匹配对密度 / 像素占比" on />
                <SpineRow mark="R" title="残差" value="N_r" note="区域统计偏离" on />
                <SpineRow mark="A" title="聚合" value="w(ρ)" note="密度→权重映射" on />
                <SpineRow mark="D" title="判定" value="三段" note="一致 / 加权 / 复核" on />
              </div>
            </div>
          </Figure>
        </div>
      </Section>

      {/* 能力二：CRAF */}
      <Section>
        <div className="grid items-center gap-12 md:grid-cols-[1fr_1fr]">
          <Figure caption="CRAF：三源证据 → 锚定噪声或 → 判定" note="K1–K6">
            <div className="space-y-3.5">
              <ScoreBar label="sparse 稀疏核 K1–K4" value={0.801} tau={0.5} note="w ≥ τ：直接并集" />
              <ScoreBar label="dense 稠密核 K5-C / K5-D" value={0.418} tau={0.5} note="w < τ：锚定后并入" />
              <ScoreBar label="block 块级 K6（DCT + Q）" value={0.38} tau={0.5} note="w < τ：锚定后并入" />
              <div className="dg-small border-t pt-3" style={{ borderColor: 'var(--dg-line)' }}>
                聚合：S = 1 − ∏(1 − s_i^w_i)，锚定源按 w_i 降权而非丢弃
              </div>
            </div>
          </Figure>
          <div>
            <div className="dg-label mb-2">能力 02</div>
            <h2 className="dg-h2">三源取证，不是一个模型的一次判断</h2>
            <p className="dg-body mt-3">
              CRAF 把取证拆成 支撑（S）→ 残差（R）→ 聚合（A）→ 判定（D）四段，每段留下可读的中间量。
              三源来自课题组自研的六篇工作：稀疏核、稠密核、块级 DCT+Q 各管一类篡改机理，
              由锚定噪声或模型统一裁决；证据图把节点与边显式输出，前端可逐节点回看。
            </p>
            <ul className="mt-5 space-y-2 text-[13px]">
              <li>· 每源独立评分、独立可解释，冲突不静默吞掉</li>
              <li>· 阈值未完成生产标定，页面上标 calibrated=false</li>
              <li>· 消融矩阵与敏感性扫描可复现（bench/ 下脚本与 CSV）</li>
            </ul>
            <div className="mt-6">
              <Btn to="/tech-adv" variant="ghost" size="sm">
                看评测与边界
              </Btn>
            </div>
          </div>
        </div>
      </Section>

      {/* 能力三：证据与存证 */}
      <Section tone="surface">
        <SectionHead
          index="能力 03"
          title="六件套证据，一屏可复核"
          lead="结论、依据、证据三级展开。原始材料、掩膜、热力图、叠加图、簇掩膜、匹配线图逐类落盘，报告带哈希与任务号。"
        />
        <div className="grid gap-3 md:grid-cols-3">
          {['原始材料', '深度掩膜', '风险热力图', '区域叠加图', '传统簇掩膜', '匹配线图'].map((n, i) => (
            <div key={n} className="dg-card dg-card-hover overflow-hidden">
              <div className="flex items-center justify-between border-b px-3 py-2" style={{ borderColor: 'var(--dg-line)' }}>
                <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>证据 {String(i + 1).padStart(2, '0')}</span>
                <span className="text-[12px]">{n}</span>
              </div>
              <div
                className="h-24"
                style={{
                  background:
                    i === 2
                      ? 'radial-gradient(circle at 62% 44%, rgba(178,58,46,0.35), rgba(178,58,46,0.06) 38%, transparent 60%), var(--dg-surface-2)'
                      : 'repeating-linear-gradient(135deg, var(--dg-surface-2) 0 6px, #eceff2 6px 12px)',
                }}
              />
            </div>
          ))}
        </div>
        <div className="dg-small mt-4">
          示意图，非样例证据。真实证据图按任务写入证据目录，报告页可直接调阅。
        </div>
      </Section>

      {/* 场景 */}
      <Section>
        <SectionHead title="三类场景，同一套证据语言" lead="金融与保险是主场景；内容平台与司法存证是外溢与辅助场景。三处结论的责任人不同，证据结构相同。" />
        <div className="grid gap-4 md:grid-cols-3">
          {SCENE.map((s, i) => (
            <div key={s.t} className="dg-card p-5">
              <div className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>0{i + 1}</div>
              <h3 className="dg-h3 mt-3">{s.t}</h3>
              <p className="dg-body mt-2 text-[13px]">{s.d}</p>
              <div className="mt-4 flex flex-wrap gap-1.5">
                {s.k.map((k) => (
                  <span key={k} className="dg-pill dg-pill--muted">{k}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Section>

      {/* CTA */}
      <Section tone="band">
        <div className="flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2">先拿一张票据试一次</h2>
            <p className="dg-body mt-2">上传后返回判定、位置、证据与记录；材料不出域，登录后可回看历史任务与报告。</p>
          </div>
          <div className="flex gap-3">
            <Btn to="/free-detect">开始检测</Btn>
            <Btn to="/enterprise-consult" variant="ghost">企业接入</Btn>
          </div>
        </div>
        <div className="mt-8">
          <Honesty>
            页面呈现的指标全部来自当次推理或已落盘的评测结果；阈值尚未完成生产标定（calibrated=false），
            视频 / 音频 / 文本 / 深度伪造为基线实现，自定义算法与 PDF 导出仍未实现。
          </Honesty>
        </div>
      </Section>
    </PublicShell>
  );
}
