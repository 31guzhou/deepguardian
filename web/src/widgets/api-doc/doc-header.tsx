import { cellLine } from './styles';

interface Props {
  baseLabel: string;
}

export default function DocHeader({ baseLabel }: Props) {
  const headerFacts: Array<[string, string]> = [
    ['基地址', baseLabel],
    ['鉴权', 'X-Api-Key: dgk_… 或 Authorization: Bearer'],
    ['响应包裹', '{code, message, request_id, data}'],
    ['版本', 'v1 · 失败 code = HTTP 状态'],
  ];

  return (
    <section className="border-b" style={cellLine}>
      <div className="dg-wrap py-14">
        <p className="dg-label">API 文档 / API DOCS · v1</p>
        <h1 className="dg-display mt-5 text-[42px] leading-[1.12]" style={{ maxWidth: 820 }}>
          五模态接口，
          <br />
          <em>一套判定契约</em>
        </h1>
        <p className="dg-lede mt-6 max-w-[680px]">
          已实装五个模态：图像、视频、音频、文本、深度伪造。图像之外的四个模态为基线算法、阈值未校准
          （calibrated=false），接口可用但不承诺准确率；自定义算法与报告 PDF 导出未实现，返回 501。
        </p>

        <div className="mt-10 grid grid-cols-1 gap-px border-y sm:grid-cols-2 lg:grid-cols-4" style={{ background: 'var(--dg-line)' }}>
          {headerFacts.map(([k, v]) => (
            <div key={k} className="px-5 py-4" style={{ background: 'var(--dg-paper)' }}>
              <div className="dg-label">{k}</div>
              <div className="dg-num mt-1.5 break-all text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-ink)' }}>{v}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}