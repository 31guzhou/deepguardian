import { Link } from 'react-router-dom';
import type { Box, DetectionData, EvidenceImage } from '../../services/api';
import ImageLayer from '../../components/ImageLayer';
import MetricPanel from '../../components/MetricPanel';
import EvidenceGrid from '../../components/EvidenceGrid';
import { presentVerdict } from '../../entities/report/model';

interface ResultCardProps {
  detectionData: DetectionData;
  /** 结果卡皮肤类（页面 CSS module 的 resultCard）。 */
  resultCardClassName: string;
  onClose: () => void;
  onStartNew: () => void;
}

/** 检测结果展示：结论 / 置信度 / 耗时 / 智能体 / 摘要 + 证据与指标。 */
export default function ResultCard({ detectionData, resultCardClassName, onClose, onStartNew }: ResultCardProps) {
  // 展示字段派生：缺失一律显示 —
  const confidenceText =
    typeof detectionData.confidence === 'number' ? `${detectionData.confidence}%` : '—';
  const totalMs = detectionData.evidence?.timings?.total_ms;
  const timeText = typeof totalMs === 'number' ? `${(totalMs / 1000).toFixed(1)}s` : '—';
  const agentsText = String(detectionData.agents?.length || 1);
  const analysisText = detectionData.rationale?.map((item) => item.text).join('；') || '无';
  const calibrated = detectionData.metrics?.calibrated === true;
  // 结论呈现单一出口：suspicious/undetermined 不再套绿色对勾（README 已知问题 #18）。
  const presentation = presentVerdict({
    verdict: detectionData.result,
    confidence: typeof detectionData.confidence === 'number' ? detectionData.confidence / 100 : 0,
    calibrated,
    crossModalApplied: detectionData.metrics?.cross_modal_applied === true,
  });
  const tone = presentation.tone;
  const toneBg = tone === 'green' ? 'bg-[#e9f2ef]' : tone === 'amber' ? 'bg-[#fbf3e3]' : tone === 'red' ? 'bg-[#f8ebe8]' : 'bg-[#f1f2f4]';
  const toneIcon = tone === 'green' ? 'fa-check text-[#1d6152]' : tone === 'amber' ? 'fa-exclamation-circle text-[#b07d1a]' : tone === 'red' ? 'fa-exclamation-triangle text-[#ad3529]' : 'fa-minus text-[#6d757e]';
  const toneText = tone === 'green' ? 'text-[#1d6152]' : tone === 'amber' ? 'text-[#b07d1a]' : tone === 'red' ? 'text-[#ad3529]' : 'text-[#6d757e]';
  const evidenceImages: Record<string, EvidenceImage> = detectionData.evidence?.images || {};
  const evidenceBoxes: Box[] = detectionData.evidence?.boxes || [];
  const overlayImage = evidenceImages.deep_heatmap?.url || evidenceImages.deep_overlay?.url;
  const reportHref = detectionData.report_id
    ? `/report-detail?report_id=${detectionData.report_id}`
    : '#';

  return (
    <div>
      <div className="dg-card  p-8">
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-xl font-bold text-[#14181d]">检测结果</h3>
          <button
            onClick={onClose}
            className="text-[#6d757e] text-[#14181d]:text-[#ad3529] transition-colors"
          >
          </button>
        </div>

        <div className={`${resultCardClassName} rounded-[2px] p-6 mb-6`}>
          <div className="flex items-center space-x-4 mb-4">
            <div className={`w-16 h-16 ${toneBg} rounded-full flex items-center justify-center`}>
              <i className={`fas ${toneIcon} text-2xl`}></i>
            </div>
            <div>
              <h4 className="text-xl font-bold text-[#14181d]">{presentation.label || '—'}</h4>
              {presentation.caveat ? (
                <p className="text-[12px] text-[#6d757e]">{presentation.caveat}</p>
              ) : null}
              <p className="text-[#6d757e]">
                {detectionData.metrics?.method
                  ? `方法：${String(detectionData.metrics.method)}${calibrated ? '' : '（阈值未校准）'}`
                  : '检测结果来自后端接口'}
              </p>
            </div>
          </div>

          <div className="grid md:grid-cols-3 gap-6 mb-6">
            <div className="text-center">
              <div className={`text-3xl font-bold ${toneText} mb-1`}>
                {confidenceText}
              </div>
              <div className="text-sm text-[#6d757e]">置信度{calibrated ? '' : '（未校准）'}</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-[#14181d] mb-1">{timeText}</div>
              <div className="text-sm text-[#6d757e]">检测时间</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-[#6d757e] mb-1">{agentsText}</div>
              <div className="text-sm text-[#6d757e]">智能体数量</div>
            </div>
          </div>

          <div className="bg-[#ece8e1] rounded-lg p-4">
            <h5 className="font-medium text-[#14181d] mb-3">检测分析摘要</h5>
            <p className="text-[#6d757e]">
              {analysisText}
            </p>
          </div>
        </div>

        {/* 证据与依据：图像模态含叠层/框，非图像模态只展示指标与 rationale */}
        <div className="grid md:grid-cols-2 gap-6 mb-6">
          {evidenceImages.original ? (
            <ImageLayer
              original={evidenceImages.original.url}
              overlay={overlayImage}
              opacity={0.65}
              boxes={evidenceBoxes}
              showBoxes={true}
            />
          ) : (
            <div className="bg-[#ece8e1] rounded-[2px] p-6 text-sm text-[#6d757e] flex items-center">
              该模态无图像证据图；判定依据与指标见右侧。
            </div>
          )}
          <MetricPanel metrics={detectionData.metrics} rationale={detectionData.rationale} />
        </div>
        {Object.keys(evidenceImages).length > 0 && (
          <div className="mb-6">
            <EvidenceGrid images={evidenceImages} />
          </div>
        )}

        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          {detectionData.report_id ? (
            <Link
              to={reportHref}
              className="dg-btn dg-btn--primary"
            >
              查看详细报告
            </Link>
          ) : (
            <span className="text-sm text-[#6d757e] self-center">本次未生成报告（report_id=null）</span>
          )}
          <button
            onClick={onStartNew}
            className="border-2 border-[#14181d] text-[#14181d] px-6 py-3 rounded-lg font-medium text-[#14181d]:bg-[#14181d] text-[#14181d]:text-white transition-colors text-center"
          >
            开始新的检测
          </button>
        </div>
      </div>
    </div>
  );
}