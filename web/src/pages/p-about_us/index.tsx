import { useEffect } from 'react';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

const METRICS = [
  {
    value: '10',
    unit: '万+',
    label: '平台累计处理业务',
    note: '平台级口径 · 合作方千载系统四类业务流程，非本作品单点实测',
  },
  {
    value: '42',
    unit: '%',
    label: '财务复核效率提升',
    note: '平台级口径 · 合作方验证批次，见申报材料 2.3.2',
  },
  {
    value: '0.906',
    unit: '',
    label: '仲裁融合 F1（MICC-F600）',
    note: '平台自测口径 · 逐图结果已落盘；论文协议口径见技术优势页',
  },
];

const ROLES = [
  {
    t: '取证算法',
    d: '六个算子（K1–K6）与双通道取证；稀疏、稠密、块级三源在证据层融合。',
    k: '课题组自有成果 · 无外部算法依赖',
  },
  {
    t: '推理工程',
    d: 'Python + Flask 推理服务、GPU 全局互斥、模型常驻单例、任务与存证落盘。',
    k: '推理链路 · 单请求内闭环',
  },
  {
    t: '平台与前端',
    d: '两套界面语言：A 鉴真档案（纸面）与 B 取证台（深色），REST 契约与报告页同源。',
    k: 'React 19 + Vite · Node 网关',
  },
  {
    t: '场景验证',
    d: '司法、金融、内容平台、企业四类场景的复核流程对齐与口径确认。',
    k: '合作方验证批次 · 平台级口径',
  },
];

const MILESTONES = [
  {
    m: '取证与裁决内核',
    d: '双通道取证 + 证据级仲裁 + CRAF 三源四段（S → R → A → D）',
    st: '达成',
    ev: '单元测试；逐图结果落盘',
  },
  {
    m: '接口与存证',
    d: '五模态 REST 接口、哈希存证、报告编号与任务号',
    st: '达成 · 真存储待核查',
    ev: '验收记录 M5',
  },
  {
    m: '前端接真',
    d: '七页接真，历史表与统计改读接口；假数据项逐条清零',
    st: '达成 · 源码级',
    ev: 'verify_no_fake.mjs 9/9 全 0',
  },
  {
    m: '界面 v2',
    d: 'A 鉴真档案 / B 取证台两套语言，共享令牌与组件',
    st: '基线达成 · 余页迁移中',
    ev: 'DESIGN.md §6 页面映射',
  },
  {
    m: '真实推理性能与阈值标定',
    d: 'P50 / P95、8 GB 显存串行化、留出集标定',
    st: '未达成',
    ev: '写在技术优势页的能力边界',
  },
];

const OUTPUT = [
  { k: '2 项', t: '授权发明专利', d: '六个算子为课题组自有成果' },
  { k: '1 篇', t: 'SCI（JVCIR）', d: '论文协议口径单列，不与平台自测混排' },
  { k: '1 套', t: '平台软件', d: '软著拟申请；代码与接口契约在仓库内' },
  { k: '1 组', t: '可复现评测脚本', d: '仲裁 vs 单通道、CASIA Oracle 上界' },
];

export default function AboutUsPage() {
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '关于我们 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  return (
    <PublicShell>
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap py-16">
          <p className="dg-label">关于我们 / ABOUT</p>
          <h1 className="dg-display mt-5" style={{ maxWidth: 880 }}>
            能证明的写在页面上，
            <br />
            <em>不能证明的不写</em>
          </h1>
          <p className="dg-lede mt-6 max-w-[640px]">
            DeepGuardian 是数字材料智能鉴伪引擎：把“这份材料有没有被改过”拆成判定、位置、依据、存证四件事，
            每一件都留下可复核的记录。团队由取证算法、推理工程、平台前端与场景验证四段分工组成。
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Btn to="/free-detect">跑一次免费检测</Btn>
            <Btn to="/tech-adv" variant="ghost">看技术原理</Btn>
          </div>
        </div>
      </section>

      <section className="border-b" style={{ background: 'var(--dg-surface)', borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap grid grid-cols-2 divide-x md:grid-cols-4" style={{ borderColor: 'var(--dg-line)' }}>
          {[
            ['4', '类场景', '司法 / 金融 / 内容平台 / 企业'],
            ['5', '检测模态', '图像 · 视频 · 音频 · 文本 · 深度伪造'],
            ['6', '取证算子', 'K1–K6 + 证据级仲裁'],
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
              {[
                ['材料进入', '原始文件按 UUID 重命名落盘，计算摘要'],
                ['双路取证', '深度通道量区域统计偏离；传统通道量同源内容重复'],
                ['证据级仲裁', '按匹配对密度分配权重，分歧按三段规则裁决'],
                ['产物落地', '判定、依据、六件套证据、哈希与任务号同一份记录'],
              ].map(([k, v], i) => (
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

      <Section tone="band">
        <SectionHead
          index="02 平台口径"
          title="三个数字，三种口径"
          lead="平台级、平台自测、论文协议分开写。任何对外数字都带口径，不把合作方批次的数据算成本作品单点实测。"
        />
        <div className="grid gap-10 md:grid-cols-3">
          {METRICS.map((m) => (
            <div key={m.label} className="border-l pl-6" style={{ borderColor: 'var(--dg-line-2)' }}>
              <div className="flex items-baseline gap-1.5">
                <span className="dg-num text-[44px] font-semibold leading-none tracking-[-0.03em]">{m.value}</span>
                {m.unit ? <span className="dg-num text-[15px]" style={{ color: 'var(--dg-ink-3)' }}>{m.unit}</span> : null}
              </div>
              <div className="mt-3 text-[13.5px] font-medium">{m.label}</div>
              <div className="dg-small mt-1.5">{m.note}</div>
            </div>
          ))}
        </div>
        <div className="mt-8">
          <Honesty>
            本页只保留有出处的数字：旧版“50 万+ 检测次数”“100+ 合作伙伴”等无口径说法已删除；
            未列入平台级统计的场景数据，一律不写。
          </Honesty>
        </div>
      </Section>

      <Section>
        <SectionHead
          index="03 分工"
          title="四段分工，接口在人之间也在系统之间"
          lead="算法出证据、工程保证可跑、平台保证可读、场景保证口径对得上。四段交付物都能在仓库里找到对应位置。"
          aside={<span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>不列具名成员 · 未获授权不展示个人信息</span>}
        />
        <div className="grid gap-px md:grid-cols-2 lg:grid-cols-4" style={{ background: 'var(--dg-line)' }}>
          {ROLES.map((r) => (
            <div key={r.t} className="flex flex-col justify-between p-6" style={{ background: 'var(--dg-surface)' }}>
              <div>
                <h3 className="text-[14.5px] font-semibold">{r.t}</h3>
                <p className="dg-small mt-2">{r.d}</p>
              </div>
              <div className="dg-num mt-5 border-t pt-3 text-[10.5px]" style={{ borderColor: 'var(--dg-line)', color: 'var(--dg-ink-3)' }}>
                {r.k}
              </div>
            </div>
          ))}
        </div>
      </Section>

      <Section tone="surface">
        <SectionHead
          index="04 里程碑"
          title="做成了什么，还差什么"
          lead="里程碑按可核查的产物记，不按宣传口径记；未达成的项留在表里，技术页有对应的能力边界。"
        />
        <div className="dg-card overflow-x-auto">
          <table className="dg-table">
            <thead>
              <tr>
                <th>里程碑</th>
                <th>内容</th>
                <th>状态</th>
                <th>依据</th>
              </tr>
            </thead>
            <tbody>
              {MILESTONES.map((m) => (
                <tr key={m.m}>
                  <td className="font-medium whitespace-nowrap">{m.m}</td>
                  <td style={{ color: 'var(--dg-ink-2)' }}>{m.d}</td>
                  <td>
                    <span className="dg-label">{m.st}</span>
                  </td>
                  <td style={{ color: 'var(--dg-ink-3)' }}>{m.ev}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="dg-small mt-3">
          2026-11-29 五模态接真与七页接真；2026-11-30 界面 v2 基线。真实推理性能（P50 / P95）因本机无 GPU 环境未测，
          在技术优势页列为缺口。
        </p>
      </Section>

      <Section>
        <SectionHead
          index="05 合作与成果"
          title="具名的只有一个，其余按口径统计"
          lead="合作方名称与数据需授权才能公开：已具名的只有千载系统，其余场景数据按验证批次统计，不列具名机构。"
        />
        <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div>
            <div className="dg-label">成果链</div>
            <div className="mt-3 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
              {OUTPUT.map((o) => (
                <div key={o.t} className="grid grid-cols-[92px_1fr] items-baseline gap-4 border-b py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
                  <span className="dg-num text-[18px] font-semibold leading-none">{o.k}</span>
                  <div>
                    <div className="text-[13.5px] font-medium">{o.t}</div>
                    <div className="dg-small mt-0.5">{o.d}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div>
            <div className="dg-label">合作与验证</div>
            <div className="mt-3 space-y-4">
              <div className="border-l pl-5" style={{ borderColor: 'var(--dg-line-2)' }}>
                <div className="text-[13.5px] font-medium">千载系统 · 平台级合作</div>
                <p className="dg-small mt-1">
                  四类业务流程接入鉴伪能力；平台累计处理与效率提升两项数据均出自该合作方的验证批次，口径见申报材料 2.3.2。
                </p>
              </div>
              <div className="border-l pl-5" style={{ borderColor: 'var(--dg-line-2)' }}>
                <div className="text-[13.5px] font-medium">司法 / 金融 / 内容平台 / 企业</div>
                <p className="dg-small mt-1">
                  四类场景按接入形态区分：司法走专业工作台与报告存证，金融走审批阻断，内容平台走批量接口，企业走本地化部署。
                  场景验证批次未获授权，不列具名机构与数量。
                </p>
              </div>
              <div className="border-l pl-5" style={{ borderColor: 'var(--dg-line-2)' }}>
                <div className="text-[13.5px] font-medium">学术口径</div>
                <p className="dg-small mt-1">
                  六篇论文对应六个算子；对外只引用可复现的评测协议，不与公开集数字混排。论文协议口径单列在技术优势页。
                </p>
              </div>
            </div>
          </div>
        </div>
      </Section>

      <Section tone="band">
        <SectionHead
          index="06 联系"
          title="三条入口，都有记录"
          lead="对接口径固定：需求走表单，试用走免费检测，集成先看契约。三条入口都留痕，便于回查与交接。"
        />
        <div className="grid gap-px md:grid-cols-3" style={{ background: 'var(--dg-line)' }}>
          {[
            { t: '企业咨询表单', d: '填写企业信息、咨询类型与月检测量，提交后 24 小时内对接。', to: '/enterprise-consult', b: '填写表单' },
            { t: '免费检测', d: '不需要账号即可跑一次，先确认材料类型与判定口径。', to: '/free-detect', b: '立即检测' },
            { t: 'API 文档', d: '五模态接口、返回字段与错误码；集成前先对契约。', to: '/api-doc', b: '看接口' },
          ].map((c) => (
            <div key={c.t} className="p-6" style={{ background: 'var(--dg-surface)' }}>
              <div className="text-[14px] font-medium">{c.t}</div>
              <p className="dg-small mt-2">{c.d}</p>
              <div className="mt-5">
                <Btn to={c.to} variant="ghost" size="sm">{c.b}</Btn>
              </div>
            </div>
          ))}
        </div>
        <p className="dg-small mt-4">
          页面不公布电话与邮箱：商务与司法对接统一走企业咨询表单，便于工单留痕与责任对应。
        </p>
      </Section>

      <section className="dg-desk dg-desk-grid">
        <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-16 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>信不信，跑一次就知道</h2>
            <p className="dg-body mt-3 max-w-[540px]">
              拿一张自己的材料试；判定、位置、依据、存证四件事会一起回来，对不对可以当场看。
            </p>
          </div>
          <div className="flex gap-3">
            <Btn to="/free-detect" variant="invert">免费检测</Btn>
            <Btn to="/tech-adv" variant="outline-invert">技术原理</Btn>
          </div>
        </div>
      </section>
    </PublicShell>
  );
}
