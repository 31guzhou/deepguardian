import { Section, SectionHead } from '../../design/ui';

const FREE = [
  { m: '图片', quota: '50', fmt: 'JPG / PNG / WEBP', cap: '10 MB' },
  { m: '音频', quota: '30', fmt: 'MP3 / WAV / FLAC', cap: '50 MB' },
  { m: '视频', quota: '10', fmt: 'MP4 / AVI / MOV', cap: '200 MB' },
  { m: '文本', quota: '100', fmt: '纯文本粘贴', cap: '无字数限制' },
];

export default function PricingFreeQuota() {
  return (
    <Section>
      <SectionHead
        index="01 免费公众服务"
        title="四种模态的基础额度，不绑支付方式"
        lead="为普通用户提供基础的媒体真伪检测服务：额度按自然月计，结果为基础版报告，支持异议处理。"
      />
      <div className="dg-card overflow-x-auto">
        <table className="dg-table">
          <thead>
            <tr>
              <th>模态</th>
              <th className="num">月额度（次）</th>
              <th>支持格式</th>
              <th className="num">单文件上限</th>
              <th>结果</th>
            </tr>
          </thead>
          <tbody>
            {FREE.map((f) => (
              <tr key={f.m}>
                <td className="font-medium">{f.m}检测</td>
                <td className="num">{f.quota}</td>
                <td className="dg-num text-[12.5px]" style={{ color: 'var(--dg-ink-2)' }}>{f.fmt}</td>
                <td className="num">{f.cap}</td>
                <td style={{ color: 'var(--dg-ink-3)' }}>基础版报告</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 grid gap-2 md:grid-cols-2">
        {[
          '处理优先级：标准队列，与付费任务同队列不同优先级',
          '支持异议处理：对结论有异议可在报告页发起复核',
          '检测结果为基础版报告，证据图按需加载',
          '免费额度按账号计，不随 API 密钥消耗',
        ].map((t) => (
          <p key={t} className="dg-small flex gap-2">
            <span style={{ color: 'var(--dg-ink-3)' }}>—</span>
            <span>{t}</span>
          </p>
        ))}
      </div>
    </Section>
  );
}