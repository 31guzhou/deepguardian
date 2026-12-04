import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

const ACCESS = [
  { t: '免费检测', d: '浏览器上传，单次结论与证据预览。适合先验证材料类型与判定口径。', to: '/free-detect' },
  { t: '专业工作台', d: '多文件批处理、证据网格与报告页。PDF 导出未实现 · 501。', to: '/judicial-detect' },
  { t: 'REST API', d: '五模态接口，同一套返回结构；密钥与调用量在 API 管理里看。', to: '/api-doc' },
  { t: '私有化部署', d: '材料不出域，推理与存储留在内网；按规模与功能定制报价。', to: '/enterprise-consult' },
];

export default function SolutionAccess() {
  return (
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
  );
}