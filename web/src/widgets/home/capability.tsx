import { Btn, Pill, Section, SectionHead } from '../../design/ui';

const MODALITY = [
  { m: '图像', api: '/v1/detect/image', out: '判定 · 置信度 · 位置 · 六件套证据', st: '已上线' },
  { m: '视频', api: '/v1/detect/video', out: '判定 · 置信度 · 关键帧证据', st: '基线 · 未标定' },
  { m: '音频', api: '/v1/detect/audio', out: '判定 · 置信度 · 频谱证据', st: '基线 · 未标定' },
  { m: '文本', api: '/v1/detect/text', out: '判定 · 置信度 · 可疑片段', st: '基线 · 未标定' },
  { m: '深度伪造', api: '/v1/detect/deepfake', out: '判定 · 置信度 · 换脸区域', st: '基线 · 未标定' },
  { m: '自定义算法', api: '/v1/algorithm/custom', out: '预留通道契约', st: '未实现 · 501' },
];

export default function HomeCapability() {
  return (
    <>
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
    </>
  );
}