import { Honesty, Section, SectionHead } from '../../design/ui';
import { ClaimGate } from '../../claims/ClaimGate';

const PLATFORM = [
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
];

const ACCURACY = {
  value: '0.906',
  label: '仲裁融合 F1（MICC-F600）',
  note: '平台自测口径 · 逐图结果已落盘；论文协议口径见技术优势页',
};

interface MetricCardProps {
  value: string;
  unit?: string;
  label: string;
  note: string;
}

function MetricCard({ value, unit, label, note }: MetricCardProps) {
  return (
    <div className="border-l pl-6" style={{ borderColor: 'var(--dg-line-2)' }}>
      <div className="flex items-baseline gap-1.5">
        <span className="dg-num text-[44px] font-semibold leading-none tracking-[-0.03em]">{value}</span>
        {unit ? <span className="dg-num text-[15px]" style={{ color: 'var(--dg-ink-3)' }}>{unit}</span> : null}
      </div>
      <div className="mt-3 text-[13.5px] font-medium">{label}</div>
      <div className="dg-small mt-1.5">{note}</div>
    </div>
  );
}

export default function AboutMetrics() {
  return (
    <Section tone="band">
      <SectionHead
        index="02 平台口径"
        title="三个数字，三种口径"
        lead="平台级、平台自测、论文协议分开写。任何对外数字都带口径，不把合作方批次的数据算成本作品单点实测。"
      />
      <div className="grid gap-10 md:grid-cols-3">
        {PLATFORM.map((m) => (
          <MetricCard key={m.label} {...m} />
        ))}
        <ClaimGate
          claim="accuracy"
          fallback={
            <MetricCard
              value="—"
              label={ACCURACY.label}
              note="阈值未完成生产标定（calibrated=false），F1 数字不展示；口径见技术优势页"
            />
          }
        >
          <MetricCard {...ACCURACY} />
        </ClaimGate>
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