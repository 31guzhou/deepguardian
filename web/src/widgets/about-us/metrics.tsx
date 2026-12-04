import { Honesty, Section, SectionHead } from '../../design/ui';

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

export default function AboutMetrics() {
  return (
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
  );
}