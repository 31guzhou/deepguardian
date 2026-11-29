import { useEffect, useState } from 'react';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

type Scene = {
  id: string;
  label: string;
  tag: string;
  claim: string;
  lead: string;
  points: { t: string; d: string }[];
  materials: string[];
  accept: { who: string; see: string; why: string }[];
  cta: { to: string; text: string }[];
};

const SCENES: Scene[] = [
  {
    id: 'judicial',
    label: '司法与执法',
    tag: 'JUDICIAL',
    claim: '报告要经得起质证，而不是只给一句“疑似篡改”',
    lead:
      '电子证据的争议点不在“像不像”，而在“谁在何时、用什么方法、对哪份材料得出了什么结论”。检测过程与被检材料一起封存，才谈得上可采信。',
    points: [
      { t: '可质证的报告结构', d: '判定横幅、逐条中文依据、六件套证据、哈希与任务号落在同一页，报告编号可被独立引用。' },
      { t: '过程留痕', d: '通道、权重、分歧度、耗时随结论一起落盘；同图输入恒定输出，作品级仲裁不引入学习参数。' },
      { t: '证据链不拆表', d: '原始文件、中间结果、最终报告三层各自留哈希，接口返回与报告页取的是同一份记录。' },
      { t: '复核而非终裁', d: '系统只给“篡改 / 建议复核 / 未发现”三态，签字复核仍是结论的最后一环，责任不被算法吞掉。' },
    ],
    materials: ['证据截图', '电子合同影像', '现场照片', '鉴定意见辅助'],
    accept: [
      { who: '复核人', see: '判定 + 置信度', why: '通道分数、分歧度、命中规则' },
      { who: '办案人', see: '位置 + 证据图', why: '掩膜、热力图、匹配线' },
      { who: '归档', see: '报告编号 + 哈希', why: '任务号、生成时间、材料摘要' },
    ],
    cta: [
      { to: '/judicial-detect', text: '打开司法检测工作台' },
      { to: '/enterprise-consult', text: '对接流程' },
    ],
  },
  {
    id: 'finance',
    label: '金融与保险',
    tag: 'FINANCE',
    claim: '把复核意见写进审批流，而不是停在截图里',
    lead:
      '票据、流水、理赔照片的争议最小单位是“这一处被改过”。结论直接回答三件事：是否拦截、是否转人工、依据是哪一条。',
    points: [
      { t: '金额与日期区域定位', d: '改写发生在数字与日期附近时，输出区域叠加图与风险热力图，复核人只看被标出的那几处。' },
      { t: '流水截图拼接检测', d: '传统通道按同源内容重复强度打分，拼接缝与重复纹理给出可读证据，而非一个总分。' },
      { t: '理赔影像重绘识别', d: '复制移动与生成类篡改分开取证，两路证据各自序列化，分歧时按三段规则裁决。' },
      { t: '结论可写进单据', d: '判定、置信度、依据条数、证据图编号可直接抄进审批意见，避免“模型说它假”。' },
    ],
    materials: ['发票金额改写', '银行流水截图', '理赔照片', '保单影像'],
    accept: [
      { who: '审批岗', see: '拦截 / 转人工 / 放行', why: '判定三态 + 置信度' },
      { who: '复核岗', see: '改在哪一处', why: '区域占比、掩膜、热力图' },
      { who: '审计', see: '这条结论怎么来的', why: '逐条依据与通道分数' },
    ],
    cta: [
      { to: '/free-detect', text: '拿一张票据试一次' },
      { to: '/pricing', text: '看计费口径' },
    ],
  },
  {
    id: 'social_media',
    label: '内容平台',
    tag: 'CONTENT',
    claim: '把二值判断拆成可疑区域，人工只复核机器标出的那几处',
    lead:
      '平台已经不缺风险标签，缺的是可复核的依据。鉴伪补上“哪一处不对、凭什么”，审核岗的处置从猜变成看。',
    points: [
      { t: '可疑区域 + 判定依据', d: '返回区域叠加、风险热力图与逐条理由，审核工单可直接挂证据图号。' },
      { t: '五模态统一契约', d: '图像、视频、音频、文本、深度伪造走同一套返回结构，接入一次覆盖多条内容线。' },
      { t: '批量入口', d: '专业检测支持多文件提交与证据网格；批量结果按任务号归档，不靠人工整理表格。' },
      { t: '二次传播不失效', d: '聊天软件压缩、截图二次传播的样本单列测试口径，衰减写在页面上，不假装无感。' },
    ],
    materials: ['UGC 图文不符', 'AI 生成配图', '二次传播压缩图', '视频关键帧'],
    accept: [
      { who: '审核岗', see: '是否下架', why: '判定 + 可疑区域' },
      { who: '申诉处理', see: '为什么判它', why: '逐条依据与证据图' },
      { who: '平台治理', see: '这类内容多不多', why: '批量任务与统计口径' },
    ],
    cta: [
      { to: '/api-doc', text: '看接口契约' },
      { to: '/enterprise-consult', text: '谈接入' },
    ],
  },
  {
    id: 'enterprise_risk',
    label: '企业安全与风控',
    tag: 'ENTERPRISE',
    claim: '反欺诈的最后一公里，落在材料本身',
    lead:
      '身份、话术、链路都可能被伪造，材料是唯一能封存比对的对象。把鉴伪接到既有风控节点上，判断有了实物依据。',
    points: [
      { t: '换脸与语音克隆', d: '深度伪造通道输出换脸区域与置信度；音视频为基线实现，阈值未标定，定位结论按需展示。' },
      { t: '合同、票据、证明文件', d: '文档影像按复制移动与拼接两类取证，给出区域级证据，不替代 OCR 与版式校验。' },
      { t: '本地化部署', d: '材料不出域：Web 本地化部署，推理与存储留在企业内网，外发只走审批后的报告。' },
      { t: '与既有流程协同', d: '不替换内容安全平台、OCR 与人工审核，只补“是不是原件”这一层，接口按 REST 对接。' },
    ],
    materials: ['换脸视频', '语音克隆', '伪造合同', '伪造证明材料'],
    accept: [
      { who: '风控岗', see: '这笔业务能不能过', why: '判定 + 材料摘要' },
      { who: '安全团队', see: '哪类伪造在增长', why: '任务记录与模态分布' },
      { who: '内审', see: '有没有越过数据边界', why: '本地部署与调用日志' },
    ],
    cta: [
      { to: '/pricing', text: '看套餐与配额' },
      { to: '/enterprise-consult', text: '提需求' },
    ],
  },
];

const DELIVER = [
  { k: '判定', field: '结论三态 + 置信度', use: '签批、拦截、转人工' },
  { k: '位置', field: '边界框 · 二值掩膜 · 风险热力图', use: '复核人只看标出的区域' },
  { k: '依据', field: '逐条中文理由 + 通道分数 + 分歧度', use: '申诉与质证时的说明材料' },
  { k: '存证', field: 'sha256 哈希 · 报告编号 · 任务号 · 时间', use: '归档与事后回查' },
];

const ACCESS = [
  { t: '免费检测', d: '浏览器上传，单次结论与证据预览。适合先验证材料类型与判定口径。', to: '/free-detect' },
  { t: '专业工作台', d: '多文件批处理、证据网格与报告页。PDF 导出未实现 · 501。', to: '/judicial-detect' },
  { t: 'REST API', d: '五模态接口，同一套返回结构；密钥与调用量在 API 管理里看。', to: '/api-doc' },
  { t: '私有化部署', d: '材料不出域，推理与存储留在内网；按规模与功能定制报价。', to: '/enterprise-consult' },
];

export default function SolutionPage() {
  const [activeSolutionCategory, setActiveSolutionCategory] = useState('judicial');

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '解决方案 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const scene = SCENES.find((s) => s.id === activeSolutionCategory) ?? SCENES[0];

  return (
    <PublicShell>
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap py-16">
          <p className="dg-label">解决方案 / SOLUTIONS</p>
          <h1 className="dg-display mt-5" style={{ maxWidth: 860 }}>
            同一套判定语言，
            <br />
            <em>落到四种签批场景</em>
          </h1>
          <p className="dg-lede mt-6 max-w-[620px]">
            司法、金融、内容平台、企业风控，看的材料不同、签批的人不同，但结论的结构相同：
            改在哪、凭什么、谁在何时判的。换场景不换证据语言。
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Btn to="/free-detect">先跑一次免费检测</Btn>
            <Btn to="/enterprise-consult" variant="ghost">企业接入</Btn>
          </div>
        </div>
      </section>

      <section className="border-b" style={{ background: 'var(--dg-surface)', borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap grid grid-cols-2 divide-x md:grid-cols-5" style={{ borderColor: 'var(--dg-line)' }}>
          {[
            ['4', '类场景', '司法 / 金融 / 内容平台 / 企业'],
            ['5', '检测模态', '图像 · 视频 · 音频 · 文本 · 深度伪造'],
            ['6', '证据件套', '原图 / 掩膜 / 热力图 / 叠加 / 簇 / 匹配线'],
            ['3', '判词状态', '篡改 / 建议复核 / 未发现'],
            ['本地', '部署形态', '材料不出域 · 内网推理'],
          ].map(([n, t, d]) => (
            <div key={t} className="px-6 py-6 first:pl-0 last:pr-0">
              <div className="flex items-baseline gap-2">
                <span className={String(n).length > 1 ? 'text-[17px] font-semibold leading-none' : 'dg-num text-[26px] font-semibold leading-none'}>{n}</span>
                <span className="text-[12.5px] font-medium">{t}</span>
              </div>
              <div className="dg-small mt-2 leading-snug">{d}</div>
            </div>
          ))}
        </div>
      </section>

      <Section>
        <SectionHead
          index="场景分类"
          title="选一个场景，看它落在谁的桌面上"
          lead="四个场景共用一套取证与仲裁；差别在于材料类型、结论去向和复核人的动作。"
        />

        <div className="flex flex-wrap gap-x-9 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
          {SCENES.map((s) => {
            const on = s.id === activeSolutionCategory;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveSolutionCategory(s.id)}
                className="relative -mt-px py-3.5 text-[14px]"
                style={{ color: on ? 'var(--dg-ink)' : 'var(--dg-ink-3)', fontWeight: on ? 600 : 400 }}
              >
                {s.label}
                {on ? <span className="absolute left-0 right-0 top-0 h-[2px]" style={{ background: 'var(--dg-ink)' }} /> : null}
              </button>
            );
          })}
        </div>

        <div className="mt-10 grid gap-14 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
          <div>
            <div className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{scene.tag}</div>
            <h2 className="dg-h2 mt-3 text-[30px]">{scene.claim}</h2>
            <p className="dg-body mt-4 max-w-[560px]">{scene.lead}</p>

            <div className="mt-8">
              {scene.points.map((p) => (
                <div key={p.t} className="border-t py-4" style={{ borderColor: 'var(--dg-line)' }}>
                  <div className="text-[14px] font-medium">{p.t}</div>
                  <p className="dg-small mt-1.5 max-w-[560px]">{p.d}</p>
                </div>
              ))}
            </div>

            <div className="mt-8 flex flex-wrap gap-3">
              {scene.cta.map((c, i) => (
                <Btn key={c.to} to={c.to} variant={i === 0 ? 'primary' : 'ghost'}>
                  {c.text}
                </Btn>
              ))}
            </div>
          </div>

          <div>
            <div className="dg-label">这类材料</div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {scene.materials.map((m) => (
                <span key={m} className="dg-pill dg-pill--muted">{m}</span>
              ))}
            </div>

            <div className="dg-label mt-10">结论落到哪儿</div>
            <div className="mt-2 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
              {scene.accept.map((a) => (
                <div key={a.who} className="border-b py-3" style={{ borderColor: 'var(--dg-line)' }}>
                  <div className="flex items-baseline justify-between gap-4">
                    <span className="text-[13.5px] font-medium">{a.who}</span>
                    <span className="text-[13px]" style={{ color: 'var(--dg-ink-2)' }}>{a.see}</span>
                  </div>
                  <div className="dg-small mt-1">依据 · {a.why}</div>
                </div>
              ))}
            </div>
            <p className="dg-small mt-4">
              结论三态由接口返回，页面不二次判定；复核人签字仍是最后一环。
            </p>
          </div>
        </div>
      </Section>

      <Section tone="surface">
        <SectionHead
          index="交付物"
          title="一次检测返回四件事"
          lead="不是一张结论截图：判定、位置、依据、存证在同一份记录里，接口与报告页读的是同一份。"
          aside={<Btn to="/api-doc" variant="ghost" size="sm">接口与字段</Btn>}
        />
        <div className="dg-card overflow-x-auto">
          <table className="dg-table">
            <thead>
              <tr>
                <th>交付物</th>
                <th>字段</th>
                <th>谁在用</th>
              </tr>
            </thead>
            <tbody>
              {DELIVER.map((d) => (
                <tr key={d.k}>
                  <td className="font-medium whitespace-nowrap">{d.k}</td>
                  <td className="dg-num text-[12.5px]" style={{ color: 'var(--dg-ink-2)' }}>{d.field}</td>
                  <td style={{ color: 'var(--dg-ink-3)' }}>{d.use}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="dg-small mt-3">
          六件套证据中，深度掩膜与簇掩膜为二值图，报告页按需加载；其余四件随单次请求返回。
        </p>
      </Section>

      <Section>
        <SectionHead
          index="接入形态"
          title="四条入口，按你的边界选"
          lead="同一套引擎，差别在材料是否允许出域、要不要批处理、有没有既有系统要对接。"
        />
        <div className="grid gap-px md:grid-cols-2 lg:grid-cols-4" style={{ background: 'var(--dg-line)' }}>
          {ACCESS.map((a) => (
            <div key={a.t} className="flex flex-col justify-between p-6" style={{ background: 'var(--dg-surface)' }}>
              <div>
                <div className="text-[14px] font-medium">{a.t}</div>
                <p className="dg-small mt-2">{a.d}</p>
              </div>
              <div className="mt-6">
                <Btn to={a.to} variant="ghost" size="sm">进入</Btn>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-6">
          <Honesty>
            场景口径：本页不承诺单点精度。阈值未完成生产标定（calibrated = false），视频 / 音频 / 文本 / 深度伪造为基线实现；
            页面上的场景数字均属平台级口径，不作本作品单点实测结论。
          </Honesty>
        </div>
      </Section>

      <section className="dg-desk dg-desk-grid">
        <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-16 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>先看你的材料长什么样</h2>
            <p className="dg-body mt-3 max-w-[540px]">
              免费检测返回判定、位置与证据预览；确认口径合适，再谈批量、接口或私有化。
            </p>
          </div>
          <div className="flex gap-3">
            <Btn to="/free-detect" variant="invert">免费检测</Btn>
            <Btn to="/enterprise-consult" variant="outline-invert">企业接入</Btn>
          </div>
        </div>
      </section>
    </PublicShell>
  );
}
