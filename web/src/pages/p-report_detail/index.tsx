import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Pill } from '../../design/ui';
import { getReport, ApiError, ReportPayload, ChainStep, EvidenceImage, Box } from '../../services/api';
import { presentVerdict, type Tone } from '../../entities/report/model';
import { reportQuery } from '../../entities/report/queries';
import ReportBanner from '../../widgets/report-banner';
import ReportEvidence from '../../widgets/report-evidence';
import ReportMetrics from '../../widgets/report-metrics';
import ReportGraph from '../../widgets/report-graph';
import ReportChain from '../../widgets/report-chain';
import ReportProvenance from '../../widgets/report-provenance';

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

export default function ReportDetailPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const reportId = searchParams.get('report_id');

  // W3b：服务端状态唯一副本进 Query；页面不再自建 payload/chain/loading/error 四份 state。
  const reportQueryResult = useQuery({ ...reportQuery(reportId ?? ''), enabled: Boolean(reportId) });
  const payload = (reportQueryResult.data ?? null) as ReportPayload | null;
  const chain: ChainStep[] = payload && Array.isArray(payload.chain_json) ? payload.chain_json : [];
  const isLoading = reportQueryResult.isLoading;
  const loadError = !reportId
    ? '未指定报告编号（缺少 report_id 查询参数）'
    : reportQueryResult.error
      ? reportQueryResult.error instanceof ApiError
        ? reportQueryResult.error.code === 404
          ? '报告不存在'
          : '报告加载失败：' + reportQueryResult.error.message
        : '报告加载失败：网络错误，请确认网关与接口基址'
      : '';

  useEffect(() => {
    const original = document.title;
    document.title = '鉴定报告 - DeepGuardian';
    return () => { document.title = original; };
  }, []);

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
  const boxes: Box[] = report?.evidence?.boxes || [];
  const metrics = report?.metrics;
  const rationale = report?.rationale || [];
  const isTampered = (payload as unknown as { is_tampered?: boolean })?.is_tampered ?? (report as unknown as { is_tampered?: boolean })?.is_tampered;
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
        <div className="dg-wrap min-h-[1200px] py-24"><p className="dg-body">正在读取报告…</p></div>
      ) : loadError ? (
        <div className="dg-wrap py-24">
          <div className="dg-card p-8">
            <Pill tone="muted">无法加载</Pill>
            <h1 className="dg-h2 mt-4">{loadError}</h1>
            <p className="dg-body mt-2">本页不使用演示数据兜底。请确认报告编号，或回到检测页重新提交。</p>
            <div className="mt-6 flex gap-3">
              <Btn to="/free-detect">去检测</Btn>
              <Btn to="/user-center" variant="ghost">检测记录</Btn>
              {reportQueryResult.error ? (
                <Btn variant="ghost" onClick={() => reportQueryResult.refetch()}>重试</Btn>
              ) : null}
            </div>
          </div>
        </div>
      ) : payload ? (
        <>
          <ReportBanner
            payload={payload}
            report={report}
            metrics={metrics}
            presentation={presentation}
            verdictTone={verdictTone}
            rationale={rationale}
            isTampered={isTampered}
          />

          <ReportEvidence images={images} boxes={boxes} />

          <ReportMetrics metrics={metrics} timings={report?.evidence?.timings} craf={report?.craf ?? undefined} />

          <ReportGraph craf={report?.craf ?? undefined} tone={verdictTone} />

          <ReportChain rationale={rationale} chain={chain} />

          <ReportProvenance report={report} />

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