import { PublicShell } from '../../components/AppShell';
import { Btn, Figure, Honesty, ScoreBar, Section, SectionHead, SpineRow } from '../../design/ui';

const ANCHORS = [
  ['arch', '总体架构'],
  ['dual', '双通道与仲裁'],
  ['craf', 'CRAF 三源'],
  ['evidence', '证据与报告'],
  ['eval', '实测与评测'],
  ['limit', '能力边界'],
] as const;

const LAYERS = [
  { l: '交互层', d: '核验员 · 复核员 · 管理员 · 企业客户四类角色的入口', k: 'React 19 + Vite' },
  { l: '接口层', d: '快速检测与专业检测两个入口，外加五模态 REST 接口', k: '/v1/detect/*' },
  { l: '取证层', d: '深度分割通道 ∥ 复制移动取证通道，并行执行', k: 'MVSS-Net / ResFCN / TS+VCS' },
  { l: '裁决层', d: '证据级权重分配、分歧三段裁决、逐条中文依据', k: 'CRAF S→R→A→D' },
  { l: '产物层', d: '六件套证据图、检测报告、哈希存证、任务号', k: 'evidence + report' },
  { l: '数据层', d: '任务 / 结果 / 仲裁 / 证据 / 报告五域，十一张表', k: 'MySQL · Redis · MinIO' },
];

const EVAL = [
  { b: 'MICC-F600', c: '平台自测', p: '90.1', r: '91.1', f1: '90.6', note: '逐图结果已落盘，可重跑' },
  { b: 'MICC-F600', c: '论文协议', p: '—', r: '—', f1: '89.14', note: 'JVCIR 论文口径，非平台复现' },
  { b: '微信压缩（社交传播）', c: '论文协议', p: '—', r: '—', f1: '52.33', note: '同一协议下八个对比方法 F1 均跌破 50' },
  { b: '仲裁融合 vs 最强单通道', c: '可复现脚本', p: '—', r: '—', f1: '0.906', note: '单通道 0.658 / 0.810；Wilcoxon p=5.4×10⁻⁴' },
  { b: 'CASIA v2.0 Oracle 上界', c: '可复现脚本', p: '—', r: '—', f1: '0.717', note: '逐图最优通道上界，估计融合空间' },
];

const DIFF = [
  { n: '单模型一票裁定', g: '只给可疑/不可疑，不定位、不给依据', a: '像素级定位 + 逐条依据 + 通道分数' },
  { n: '商用检测 API', g: '需联网调用，材料外传；成本按次', a: '本地化部署，材料不出域；一次请求返回全链路证据' },
  { n: '文档 OCR / 版式识别', g: '解决“写的是什么”，不解决“原件是否被改”', a: '解决“是不是原件”；可协同，不替代' },
  { n: '内容安全平台', g: '面向平台合规底线的风险标签', a: '面向审核岗的签批依据：结论落到单据与责任人' },
];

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

      <Section id="arch">
        <SectionHead
          index="01 总体架构"
          title="六层分工，两路证据独立完整"
          lead="交互、接口、取证、裁决、产物、数据。两路证据各自序列化、互不拆表，只在裁决层汇合。"
        />
        <div className="dg-card overflow-hidden">
          {LAYERS.map((x, i) => (
            <div
              key={x.l}
              className="grid grid-cols-1 gap-1 border-b px-5 py-3.5 md:grid-cols-[120px_1fr_180px] md:items-center"
              style={{ borderColor: 'var(--dg-line)', borderBottomWidth: i === LAYERS.length - 1 ? 0 : 1 }}
            >
              <span className="text-[13px] font-medium">{x.l}</span>
              <span className="dg-body text-[13px]">{x.d}</span>
              <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{x.k}</span>
            </div>
          ))}
        </div>
        <p className="dg-small mt-3">
          职责边界：本作品承担取证与裁决（双通道取证、证据级仲裁、逐条依据、证据落盘）；业务流转、报告排版与账号配额由平台承担。
        </p>
      </Section>

      <Section id="dual" tone="surface">
        <SectionHead
          index="02 双通道与仲裁"
          title="敏感域互补，权重随证据密度自适应"
          lead="深度通道覆盖生成/全局类篡改的统计偏离；传统通道覆盖局部拼贴的内容重复。两路在证据级由仲裁层统一裁决。"
        />
        <div className="grid items-start gap-6 md:grid-cols-2">
          <Figure caption="仲裁四段：S → R → A → D" note="确定性规则">
            <div className="dg-spine pt-1">
              <SpineRow mark="S" title="支撑度 S" value="0.80" note="同源内容重复强度（匹配对密度 / 像素占比）" on />
              <SpineRow mark="R" title="残差 R" value="0.42" note="区域统计偏离强度（深度掩膜）" on />
              <SpineRow mark="A" title="聚合 A" value="w = 0.27" note="权重随证据密度自适应：w < τ 锚定，w ≥ τ 直接并集" on />
              <SpineRow mark="D" title="判定 D" value="一致" note="分歧度 0.38 未越段，输出加权融合结论" on />
            </div>
          </Figure>
          <div>
            <h3 className="dg-h3">三段裁决处理分歧</h3>
            <table className="dg-table mt-3">
              <thead>
                <tr>
                  <th>分歧度</th>
                  <th>处置</th>
                  <th>输出</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>低</td>
                  <td>一致</td>
                  <td>直接输出，理由一条</td>
                </tr>
                <tr>
                  <td>中</td>
                  <td>加权融合</td>
                  <td>输出结论 + 两路分数</td>
                </tr>
                <tr>
                  <td>高</td>
                  <td>建议人工复核</td>
                  <td>疑篡改，附冲突说明</td>
                </tr>
              </tbody>
            </table>
            <ul className="mt-5 space-y-2 text-[13px]">
              <li>· 同图输入恒定输出，作品级仲裁不引入学习参数</li>
              <li>· 每路带 ms 耗时字段，瓶颈可定位</li>
              <li>· 证据与结论同源：一次请求内完成，不跨接口拼装</li>
            </ul>
          </div>
        </div>
      </Section>

      <Section id="craf">
        <SectionHead
          index="03 CRAF 三源"
          title="把取证拆成四段，每段可读"
          lead="CRAF = 支撑 → 残差 → 聚合 → 判定。三源分别来自课题组自研的稀疏核、稠密核与块级 DCT+Q 工作，按锚定噪声或统一裁决。"
        />
        <div className="grid items-start gap-6 md:grid-cols-[1fr_1fr]">
          <Figure caption="三源分数与 τ 阈值位" note="calibrated=false">
            <div className="space-y-3.5">
              <ScoreBar label="sparse 稀疏核 K1–K4" value={0.801} tau={0.5} note="w ≥ τ：直接进入并集" />
              <ScoreBar label="dense 稠密核 K5-C / K5-D" value={0.418} tau={0.5} note="w < τ：锚定，降权并入" />
              <ScoreBar label="block 块级 K6（DCT + Q）" value={0.38} tau={0.5} note="w < τ：锚定，降权并入" />
            </div>
          </Figure>
          <Figure caption="证据图：节点与边显式输出" note="示意 · 源 / 中间量 / 结论">
            <svg viewBox="0 0 320 190" className="mx-auto w-full" style={{ maxWidth: 460 }}>
              <g stroke="var(--dg-line-2)" strokeWidth="1" fill="none">
                <path d="M40 30 L100 60" />
                <path d="M40 30 L100 120" />
                <path d="M100 60 L170 60" />
                <path d="M100 120 L170 100" />
                <path d="M170 60 L245 80" />
                <path d="M170 100 L245 80" />
                <path d="M245 80 L290 130" />
              </g>
              {[
                [40, 30, 'IMG'],
                [100, 60, 'K1'],
                [100, 120, 'K3'],
                [170, 60, 'S'],
                [170, 100, 'R'],
                [245, 80, 'A'],
                [290, 130, 'D'],
              ].map(([x, y, t]) => (
                <g key={String(t)}>
                  <rect x={Number(x) - 15} y={Number(y) - 9} width="30" height="18" fill="var(--dg-surface)" stroke="var(--dg-ink-3)" />
                  <text x={Number(x)} y={Number(y) + 3.5} textAnchor="middle" fontSize="8" fill="var(--dg-ink)" fontFamily="var(--dg-font-mono)">
                    {t}
                  </text>
                </g>
              ))}
            </svg>
          </Figure>
        </div>
        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {[
            ['锚定而非丢弃', 'w < τ 的源不被剔除，按权重降权并入，避免小证据被静默吞掉'],
            ['两源并集', 'w ≥ τ 的源直接进入并集，保证强证据不被稀释'],
            ['结果可回放', '节点、边、权重、依据全部落盘，报告与接口返回同一份'],
          ].map(([t, d]) => (
            <div key={t} className="dg-card p-4">
              <div className="text-[13px] font-medium">{t}</div>
              <p className="dg-small mt-1.5">{d}</p>
            </div>
          ))}
        </div>
      </Section>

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

      <Section id="eval">
        <SectionHead
          index="05 实测与评测"
          title="每个数字都带口径"
          lead="平台自测、论文协议、可复现脚本三种口径分开写。逐图结果全部落盘，可重跑，不用口头数字。"
          aside={<Btn to="/api-doc" variant="ghost" size="sm">接口与字段</Btn>}
        />
        <div className="dg-card overflow-x-auto">
          <table className="dg-table">
            <thead>
              <tr>
                <th>基准 / 对比</th>
                <th>口径</th>
                <th className="num">P</th>
                <th className="num">R</th>
                <th className="num">F1</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              {EVAL.map((e) => (
                <tr key={e.b}>
                  <td className="font-medium">{e.b}</td>
                  <td style={{ color: 'var(--dg-ink-3)' }}>{e.c}</td>
                  <td className="num">{e.p}</td>
                  <td className="num">{e.r}</td>
                  <td className="num">{e.f1}</td>
                  <td style={{ color: 'var(--dg-ink-3)' }}>{e.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-4">
          {[
            ['10–25 s', '单图端到端（本地）'],
            ['0.5 s', '深度纯推理'],
            ['20.2 s', '传统通道（高分辨率）'],
            ['14 s/幅', '连续批处理'],
          ].map(([v, l]) => (
            <div key={l} className="dg-card p-4">
              <div className="dg-num text-[20px] font-semibold">{v}</div>
              <div className="dg-small mt-1">{l}</div>
            </div>
          ))}
        </div>
      </Section>

      <Section id="limit" tone="band">
        <SectionHead
          index="06 能力边界"
          title="尚未做到的事，写在同一页"
          lead="把边界放在技术页而不是藏进文档：评审能问到的，这里先答。"
        />
        <div className="grid gap-4 md:grid-cols-2">
          {[
            ['阈值未完成生产标定', '当前所有阈值均为初值，calibrated=false。敏感性扫描已覆盖三轴，但未做留出集标定，因此不主张跨数据集精度。'],
            ['移除类（inpainting）像素定位弱', 'realB 上 removal 像素 F1 0.074 / IoU 0.035；判定可给，定位不可用。'],
            ['小规模评测集无统计效力', 'realB 仅 104 幅、无负样本，只能看趋势，不能作为精度结论。'],
            ['消融未能分离 N 源与 K6 贡献', 'N-source 行与 K6 行数值同值，说明当前消融设计还测不出两者差异。'],
          ].map(([t, d], i) => (
            <div key={t} className="dg-card p-5">
              <div className="dg-num text-[11px]" style={{ color: 'var(--dg-suspect)' }}>缺口 0{i + 1}</div>
              <div className="mt-1.5 text-[13px] font-medium">{t}</div>
              <p className="dg-small mt-1.5">{d}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section>
        <SectionHead index="07 差异化" title="与既有供给的位置关系" lead="不主张替代，只把判断位置讲清楚：识别解决“写得对不对”，鉴伪解决“是不是原件”。" />
        <div className="dg-card overflow-hidden">
          <table className="dg-table">
            <thead>
              <tr>
                <th>既有路线</th>
                <th>它解决什么</th>
                <th>本作品补什么</th>
              </tr>
            </thead>
            <tbody>
              {DIFF.map((d) => (
                <tr key={d.n}>
                  <td className="font-medium">{d.n}</td>
                  <td style={{ color: 'var(--dg-ink-2)' }}>{d.g}</td>
                  <td style={{ color: 'var(--dg-ink)' }}>{d.a}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
          <div className="dg-small">成果链：2 项授权发明专利 · 1 篇 SCI（JVCIR） · 平台软件（软著拟申请） · 可复现评测脚本</div>
          <Btn to="/free-detect">用一张图验证</Btn>
        </div>
        <div className="mt-6">
          <Honesty>
            上文所有百分比与秒数均来自已落盘的平台自测或论文口径，未使用演示数据；视频 / 音频 / 文本 / 深度伪造为基线实现，
            阈值未标定，跨模态精度不作承诺。
          </Honesty>
        </div>
      </Section>
    </PublicShell>
  );
}
