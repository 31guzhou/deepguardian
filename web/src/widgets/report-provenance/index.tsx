import type { ReportPayload } from '../../services/api';

interface Props {
  report: ReportPayload['report'] | undefined;
}

export default function ReportProvenance({ report }: Props) {
  const prov = (report as unknown as {
    provenance?: {
      file?: { sha256?: string; bytes?: number };
      metadata?: Record<string, unknown>;
      fingerprint?: { phash64?: string | null };
      note?: string;
    };
  })?.provenance;
  const provMeta = (prov?.metadata || {}) as Record<string, unknown>;
  const aiHints = Array.isArray(provMeta.ai_generator_hints) ? (provMeta.ai_generator_hints as string[]) : [];

  return (
    <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
      <div className="dg-wrap py-10">
        <h2 className="dg-h2">内容溯源</h2>
        <p className="dg-small mt-2 max-w-[760px]">
          来源线索来自文件元数据，可被改写或剥离；C2PA 只探测是否存在、不做验签。下方指纹用于在本租户内比对近似件，不等于传播链。
        </p>
        <div className="mt-5 grid gap-px md:grid-cols-2" style={{ background: 'var(--dg-line)' }}>
          {([
            ['文件 SHA-256', String(prov?.file?.sha256 || '—')],
            ['感知哈希 phash64', prov?.fingerprint?.phash64 || '未提取'],
            ['C2PA / JUMBF', provMeta.c2pa_present ? '检测到（未验签）' : '未检测到'],
            ['EXIF', provMeta.exif_present ? '存在' : '缺失（不代表伪造）'],
            ['相机 / 软件', [provMeta.camera_make, provMeta.camera_model, provMeta.software].filter(Boolean).join(' · ') || '—'],
            ['AI 生成器线索', aiHints.length > 0 ? aiHints.join('、') : '无'],
          ] as Array<[string, string]>).map(([k, v]) => (
            <div key={k} className="px-4 py-3" style={{ background: 'var(--dg-surface)' }}>
              <div className="dg-label">{k}</div>
              <div className="dg-num mt-1 break-all text-[12px]">{v}</div>
            </div>
          ))}
        </div>
        {prov?.note ? <p className="dg-small mt-3">{prov.note}</p> : null}
      </div>
    </section>
  );
}