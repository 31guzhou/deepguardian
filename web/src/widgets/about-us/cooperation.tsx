import { Section, SectionHead } from '../../design/ui';

const OUTPUT = [
  { k: '2 项', t: '授权发明专利', d: '六个算子为课题组自有成果' },
  { k: '1 篇', t: 'SCI（JVCIR）', d: '论文协议口径单列，不与平台自测混排' },
  { k: '1 套', t: '平台软件', d: '软著拟申请；代码与接口契约在仓库内' },
  { k: '1 组', t: '可复现评测脚本', d: '仲裁 vs 单通道、CASIA Oracle 上界' },
];

export default function AboutCooperation() {
  return (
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
  );
}