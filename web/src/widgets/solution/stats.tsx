export default function SolutionStats() {
  return (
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
  );
}