import { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Pill } from '../../design/ui';
import EvidenceGraphView from '../../components/EvidenceGraph';
import { getReport, ApiError, ReportPayload, ChainStep, EvidenceImage, Box, CrafPayload } from '../../services/api';
import { presentVerdict, type Tone } from '../../entities/report/model';

const CONTENT_ZH: Record<string, string> = { image: '图片文件', deepfake: '深度伪造图片', video: '视频文件', audio: '音频文件', text: '文本文件' };
const EVIDENCE_ZH: Record<string, string> = {
  original: '原始材料',
  deep_overlay: '区域叠加',
  deep_heatmap: '风险热力图',
  deep_mask: '深度掩膜',
  trad_mask: '传统簇掩膜',
  trad_lines: '匹配线图',
};
const EVIDENCE_ORDER = ['original', 'deep_overlay', 'deep_heatmap', 'trad_lines', 'deep_mask', 'trad_mask'];

const toneToPill = (t: Tone): 'forged' | 'suspect' | 'clear' | 'muted' =>
  t === 'red' ? 'forged' : t === 'amber' ? 'suspect' : t === 'green' ? 'clear' : 'muted';

const fmtBytes = (n?: number): string => {
  if (!Number.isFinite(n) || !n) return '';
  const u = ['B', 'KB', 'MB', 'GB'];
  let v = n as number;
  let i = 0;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i += 1; }
  return v.toFixed(1) + ' ' + u[i];
};

const num = (v: unknown, digits = 3): string => (typeof v === 'number' ? v.toFixed(digits) : '—');

export default function ReportDetailPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const reportId = searchParams.get('report_id');
  const [payload, setPayload] = useState<ReportPayload | null>(null);
  const [chain, setChain] = useState<ChainStep[]>([]);
  const [loadError, setLoadError] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [activeEvidence, setActiveEvidence] = useState<string>('original');

  useEffect(() => {
    const original = document.title;
    document.title = '鉴定报告 - DeepGuardian';
    return () => { document.title = original; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      if (!reportId) {
        setLoadError('未指定报告编号（缺少 report_id 查询参数）');
        setIsLoading(false);
        return;
      }
      setIsLoading(true);
      setLoadError('');
      try {
        const result = await getReport(reportId, 'json');
        if (typeof result === 'string') throw new ApiError('报告格式不支持', { code: 500 });
        if (cancelled) return;
        setPayload(result);
        setChain(Array.isArray(result.chain_json) ? result.chain_json : []);
      } catch (error) {
        if (cancelled) return;
        setPayload(null);
        setChain([]);
        setLoadError(error instanceof ApiError
          ? (error.code === 404 ? '报告不存在' : '报告加载失败：' + (error.message.includes('（') ? error.message : error.message + '（' + error.code + '）'))
          : '报告加载失败：网络错误，请确认网关与接口基址');
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, [reportId]);

  const handleDownloadHtml = async () => {
    if (!reportId) return;
    try {
      const html = await getReport(reportId, 'html');
      if (typeof html !== 'string') throw new Error('HTML 报告格式异常');
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'dg-report-' + reportId + '.html';
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      alert(error instanceof ApiError ? 'HTML 报告下载失败：' + error.message + '（' + error.code + '）' : 'HTML 报告下载失败：网络错误');
    }
  };
  const handleDownloadPdf = () => alert('PDF 导出未启用（X-16）：请下载 HTML 报告，或用浏览器打印另存为 PDF');
  const handleObjection = () => reportId && navigate('/objection-handle?report_id=' + reportId);
  const handleExpertReview = () => reportId && navigate('/objection-handle?report_id=' + reportId + '&type=expert_review');

  const report = payload?.report;
  const images: Record<string, EvidenceImage> = report?.evidence?.images || {};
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
  const boxes: Box[] = report?.evidence?.boxes || [];
  const metrics = report?.metrics;
  const timings = report?.evidence?.timings;
  const rationale = report?.rationale || [];
  const craf = (report?.craf ?? undefined) as CrafPayload | undefined;
  const isTampered = (payload as unknown as { is_tampered?: boolean })?.is_tampered ?? (report as unknown as { is_tampered?: boolean })?.is_tampered;
  const graph = craf?.evidence_graph ?? null;
  const graphSummary = graph ? graph.nodes.length + ' 节点 / ' + (graph.edges || []).length + ' 边' : '未返回图谱';
  const activeImg = images[activeEvidence] || images.original;
  // 结论呈现单一出口（v2 §4.3）：页面不再自己决定颜色/文案。
  const presentation = payload
    ? presentVerdict({
      verdict: payload.verdict,
      confidence: typeof payload.confidence === 'number' ? payload.confidence : 0,
      calibrated: metrics?.calibrated === true,
      crossModalApplied: metrics?.cross_modal_applied === true,
    })
    : null;
  const verdictTone = presentation ? toneToPill(presentation.tone) : 'muted';
  const available = EVIDENCE_ORDER.filter((k) => images[k]);

  return (
    <PublicShell>
      <div className="dg-noprint border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
        <div className="dg-wrap flex flex-wrap items-center justify-between gap-3 py-4">
          <div className="flex items-center gap-3">
            <span className="dg-label">鉴定报告 / REPORT</span>
            <span className="dg-num text-[12px]" style={{ color: 'var(--dg-ink-3)' }}>{reportId || '未指定报告编号'}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <Btn size="sm" variant="ghost" onClick={handleDownloadHtml}>下载 HTML</Btn>
            <Btn size="sm" variant="ghost" onClick={() => window.print()}>打印 / 存 PDF</Btn>
            <Btn size="sm" variant="ghost" onClick={handleDownloadPdf}>PDF 导出</Btn>
          </div>
        </div>
      </div>

      {isLoading ? (
        <div className="dg-wrap py-24"><p className="dg-body">正在读取报告…</p></div>
      ) : loadError ? (
        <div className="dg-wrap py-24">
          <div className="dg-card p-8">
            <Pill tone="muted">无法加载</Pill>
            <h1 className="dg-h2 mt-4">{loadError}</h1>
            <p className="dg-body mt-2">本页不使用演示数据兜底。请确认报告编号，或回到检测页重新提交。</p>
            <div className="mt-6 flex gap-3">
              <Btn to="/free-detect">去检测</Btn>
              <Btn to="/user-center" variant="ghost">检测记录</Btn>
            </div>
          </div>
        </div>
      ) : payload ? (
        <>
          {/* 判定横幅 */}
          <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
            <div className="dg-wrap grid gap-8 py-10 md:grid-cols-[minmax(0,1fr)_320px] md:items-start">
              <div>
                <div className="flex flex-wrap items-center gap-3">
                  <Pill tone={verdictTone}>{payload?.verdict === 'fake' ? '篡改' : payload?.verdict === 'real' ? '通过' : payload?.verdict === 'suspicious' ? '待复核' : '未知'}</Pill>
                  <span className="dg-label">{CONTENT_ZH[String(report?.content_type || '')] || '未知内容'} · {report?.filename || '—'}</span>
                </div>
                <h1 className="mt-4 text-[34px] font-semibold leading-tight tracking-[-0.03em]" style={{ color: verdictTone === 'forged' ? 'var(--dg-forged)' : verdictTone === 'suspect' ? 'var(--dg-suspect)' : verdictTone === 'clear' ? 'var(--dg-clear)' : 'var(--dg-ink)' }}>
                  {presentation?.label || '—'}
                </h1>
                {presentation?.caveat ? (
                  <p className="dg-small mt-2" style={{ color: 'var(--dg-ink-3)' }}>{presentation.caveat}</p>
                ) : null}
                <p className="dg-body mt-3 max-w-[640px]">
                  {rationale.length > 0 ? rationale.map((r) => r.text).join('；') : isTampered ? '判定为篡改内容，仲裁指标见下。' : '未发现篡改特征，仲裁指标见下。'}
                </p>
                <div className="mt-6 flex flex-wrap gap-6">
                  {[
                    ['置信度', (typeof payload.confidence === 'number' ? payload.confidence : 0).toFixed(2)],
                    ['篡改区域占比', num(payload.tampered_ratio ?? (report as unknown as { tampered_ratio?: number })?.tampered_ratio, 3)],
                    ['通道分支', metrics?.branch || '—'],
                    ['阶段', metrics?.stage || '—'],
                  ].map(([k, v]) => (
                    <div key={k}>
                      <div className="dg-label">{k}</div>
                      <div className="dg-num mt-1 text-[18px]">{v}</div>
                    </div>
                  ))}
                </div>
              </div>
              <div className="dg-card p-5">
                <div className="dg-label mb-3">存证</div>
                <div className="space-y-2.5 text-[12px]">
                  <div className="flex justify-between gap-3"><span style={{ color: 'var(--dg-ink-3)' }}>报告编号</span><span className="dg-num break-all text-right">{payload.report_id}</span></div>
                  <div className="flex justify-between gap-3"><span style={{ color: 'var(--dg-ink-3)' }}>任务号</span><span className="dg-num break-all text-right">{payload.task_id}</span></div>
                  <div className="flex justify-between gap-3"><span style={{ color: 'var(--dg-ink-3)' }}>生成时间</span><span className="dg-num">{payload.created_at || report?.created_at || '—'}</span></div>
                  <div className="border-t pt-2.5" style={{ borderColor: 'var(--dg-line)' }}>
                    <div className="dg-label mb-1">report sha256</div>
                    <div className="dg-num break-all" style={{ color: 'var(--dg-ink-2)' }}>{payload.report_sha256 || '—'}</div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          {/* 证据主视图 */}
          <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
            <div className="dg-wrap grid gap-8 py-10 md:grid-cols-[minmax(0,1fr)_260px] md:items-start">
              <div className="dg-card dg-crop" style={{ overflow: 'hidden' }}>
                <div className="relative" style={{ background: '#0e151b' }}>
                  {activeImg ? (
                    <div className="relative mx-auto" style={{ maxWidth: activeImg.w ? Math.min(activeImg.w, 900) : 900 }}>
                      <img src={activeImg.url} alt={EVIDENCE_ZH[activeEvidence] || activeEvidence} style={{ display: 'block', width: '100%', height: 'auto' }} />
                      {activeEvidence === 'original' || activeEvidence === 'deep_overlay' ? (
                        boxes.map((b, i) => (
                          <span
                            key={i}
                            style={{
                              position: 'absolute',
                              left: b.x * 100 + '%', top: b.y * 100 + '%',
                              width: b.w * 100 + '%', height: b.h * 100 + '%',
                              border: '2px solid #ad3529', boxShadow: '0 0 0 1px rgba(255,255,255,0.35) inset',
                            }}
                          >
                            <span className="dg-num" style={{ position: 'absolute', left: -2, top: -20, fontSize: 11, background: '#ad3529', color: '#fff', padding: '1px 5px' }}>
                              {b.score.toFixed(2)}
                            </span>
                          </span>
                        ))
                      ) : null}
                    </div>
                  ) : (
                    <div className="flex h-[320px] items-center justify-center"><span className="dg-small">本报告没有返回证据图</span></div>
                  )}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3 border-t px-4 py-2.5" style={{ borderColor: 'var(--dg-line)' }}>
                  <span className="text-[12.5px]">{EVIDENCE_ZH[activeEvidence] || activeEvidence}</span>
                  <span className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
                    {activeImg ? activeImg.w + '×' + activeImg.h + (activeImg.sha256 ? ' · ' + activeImg.sha256.slice(0, 12) : '') : '—'}
                  </span>
                </div>
              </div>

              <div>
                <div className="dg-label mb-3">证据件套（{available.length}）</div>
                <div className="grid grid-cols-2 gap-2">
                  {available.map((k) => (
                    <button
                      key={k}
                      type="button"
                      onClick={() => setActiveEvidence(k)}
                      className="border px-2.5 py-2 text-left text-[12px] transition-colors"
                      style={{
                        borderColor: activeEvidence === k ? 'var(--dg-ink)' : 'var(--dg-line)',
                        background: activeEvidence === k ? 'var(--dg-surface-2)' : '#fff',
                      }}
                    >
                      {EVIDENCE_ZH[k] || k}
                    </button>
                  ))}
                </div>
                <div className="dg-small mt-4 leading-relaxed">
                  证据图由后端逐类落盘、独立序列化；本页只做展示，不做二次加工。
                </div>
              </div>
            </div>
          </section>

          {/* 仲裁指标 */}
          <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
            <div className="dg-wrap py-10">
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <h2 className="dg-h2">仲裁指标</h2>
                <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
                  calibrated = {String(metrics?.calibrated ?? false)} · backend = {String(metrics?.backend || '—')} · device = {String(metrics?.device || '—')}
                </span>
              </div>
              <div className="mt-6 grid gap-8 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
                <div className="dg-card overflow-hidden">
                  <table className="dg-table">
                    <tbody>
                      {[
                        ['支撑度 s1', num(metrics?.s1)],
                        ['残差 s2', num(metrics?.s2)],
                        ['权重 w', num(metrics?.w)],
                        ['分歧度', num(metrics?.divergence)],
                        ['裁决阶段', String(metrics?.stage || '—')],
                        ['分支', String(metrics?.branch || '—')],
                        ['匹配对数', String(metrics?.pair_count ?? '—')],
                        ['簇数', String(metrics?.cluster_count ?? '—')],
                        ['簇面积占比', num(metrics?.cluster_area_ratio)],
                        ['深度像素覆盖', num(metrics?.pixel_cov_deep)],
                      ].map(([k, v]) => (
                        <tr key={k}>
                          <td style={{ color: 'var(--dg-ink-3)', width: '42%' }}>{k}</td>
                          <td className="num">{v}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div>
                  <div className="dg-label mb-3">耗时分解（ms）</div>
                  <div className="space-y-3">
                    {[['预处理 pre', timings?.pre_ms], ['深度通道 deep', timings?.deep_ms], ['传统通道 trad', timings?.trad_ms], ['仲裁 arb', timings?.arb_ms], ['证据生成 evi', timings?.evi_ms], ['合计 total', timings?.total_ms]].map(([k, v]) => {
                      const total = typeof timings?.total_ms === 'number' && timings.total_ms > 0 ? timings.total_ms : 1;
                      const val = typeof v === 'number' ? v : 0;
                      return (
                        <div key={String(k)}>
                          <div className="mb-1 flex justify-between text-[12px]">
                            <span style={{ color: 'var(--dg-ink-2)' }}>{k}</span>
                            <span className="dg-num" style={{ color: 'var(--dg-ink-3)' }}>{val.toFixed(1)}</span>
                          </div>
                          <div className="dg-bar"><i style={{ width: Math.min(100, (val / total) * 100) + '%' }} /></div>
                        </div>
                      );
                    })}
                  </div>
                  {craf ? (
                    <>
                      <div className="dg-label mb-3 mt-8">CRAF 证据源（{String(craf.plan?.kernels?.join(', ') || '—')}）</div>
                      <div className="space-y-2.5">
                        {(craf.sources || []).map((kind) => {
                          const score = craf.source_scores?.[kind];
                          return (
                            <div key={kind} className="flex items-center justify-between text-[12.5px]">
                              <span style={{ color: 'var(--dg-ink-2)' }}>{kind}</span>
                              <span className="dg-num" style={{ color: 'var(--dg-ink-3)' }}>
                                {typeof score === 'number' ? score.toFixed(3) : '—'}
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    </>
                  ) : null}
                </div>
              </div>
            </div>
          </section>

          {/* 证据图谱（CRAF evidence_graph） */}
          <section className="border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
            <div className="dg-wrap py-10">
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <div>
                  <h2 className="dg-h2">证据图谱</h2>
                  <p className="dg-body mt-2 max-w-[720px]">
                    裁决阶段生成的节点与边：编码史（Q）调制路由，路由决定命中哪些内核，证据源按权重并入判定。
                    点节点可看到它的原始字段与入边理由。
                  </p>
                </div>
                <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>
                  {graphSummary} · mode {String(craf?.mode || '—')}
                </span>
              </div>
              <div className="mt-6">
                {graph ? (
                  <EvidenceGraphView graph={graph} tone={verdictTone === 'muted' ? 'suspect' : verdictTone} />
                ) : (
                  <div className="dg-card p-6">
                    <p className="dg-body" style={{ color: 'var(--dg-ink-3)' }}>
                      本报告没有返回证据图谱（report.craf.evidence_graph 为空）。旧版遗留报告或 legacy 两源路径会走到这里；
                      重新检测一次即可得到图谱。
                    </p>
                  </div>
                )}
              </div>
            </div>
          </section>

          {/* 判定依据 + 证据链 */}
          <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
            <div className="dg-wrap grid gap-10 py-10 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
              <div>
                <h2 className="dg-h2">判定依据</h2>
                {rationale.length > 0 ? (
                  <ol className="mt-5 space-y-3">
                    {rationale.map((r, i) => (
                      <li key={r.code + i} className="border-l pl-4" style={{ borderColor: 'var(--dg-line-2)' }}>
                        <div className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>{r.code}</div>
                        <div className="mt-1 text-[13.5px]" style={{ color: 'var(--dg-ink-2)' }}>{r.text}</div>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="dg-body mt-5" style={{ color: 'var(--dg-ink-3)' }}>
                    本报告未返回逐条依据（rationale 为空）。仲裁中间量已在上方列出，可据此复核。
                  </p>
                )}
              </div>
              <div>
                <h2 className="dg-h2">证据链</h2>
                <div className="dg-spine mt-5">
                  {chain.length > 0 ? chain.map((c, i) => (
                    <div key={c.step + i} className="dg-spine-row" data-mark={String(i + 1)} data-state="on">
                      <div className="flex items-baseline justify-between gap-3">
                        <span className="text-[13px] font-medium">{c.step}</span>
                        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{c.at || '—'}</span>
                      </div>
                      <div className="dg-num mt-1 break-all text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>
                        {c.report_sha256 || c.sha256 || ''}
                      </div>
                    </div>
                  )) : <p className="dg-small">本报告未返回链路步骤。</p>}
                </div>
              </div>
            </div>
          </section>

          {/* 内容溯源（来源线索，不判真伪） */}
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

          {/* 操作 */}
          <section>
            <div className="dg-wrap flex flex-wrap items-center justify-between gap-4 py-10">
              <div className="flex flex-wrap gap-2">
                <Btn size="sm" variant="ghost" onClick={handleObjection}>申请异议</Btn>
                <Btn size="sm" variant="ghost" onClick={handleExpertReview}>申请专家复核</Btn>
                <Btn size="sm" variant="ghost" onClick={handleDownloadHtml}>下载 HTML 报告</Btn>
              </div>
              <span className="dg-small">文件大小 {fmtBytes((report as unknown as { file_bytes?: number })?.file_bytes) || '—'}</span>
            </div>
            <div className="dg-wrap pb-12">
              <Honesty>
                本页所有数值来自当次推理与仲裁记录，未使用演示数据；阈值未完成生产标定（calibrated=false），
                报告未经人工复核时只能作为审核辅助依据。
              </Honesty>
            </div>
          </section>
        </>
      ) : null}
    </PublicShell>
  );
}
