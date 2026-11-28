

import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import styles from './styles.module.css';
import { ReportData } from './types';
import { getReport, ApiError, ReportPayload, ChainStep, EvidenceImage, Box } from '../../services/api';
import ImageLayer from '../../components/ImageLayer';
import MetricPanel from '../../components/MetricPanel';

const verdictLabel = (verdict: string): string => {
  const labels: Record<string, string> = {
    real: '真实内容',
    fake: '伪造内容',
    suspicious: '可疑内容',
    undetermined: '无法判定',
  };
  return labels[verdict] || verdict || '未知';
};

const CONTENT_TYPE_ZH: Record<string, string> = {
  image: '图片文件',
  deepfake: '深度伪造图片',
  video: '视频文件',
  audio: '音频文件',
  text: '文本文件',
};

const contentTypeLabel = (contentType?: string): string => {
  if (!contentType) return '未知内容';
  return CONTENT_TYPE_ZH[contentType] || `${contentType} 文件`;
};

const formatBytes = (bytes: number): string => {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = bytes;
  let index = 0;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${value.toFixed(1)} ${units[index]}`;
};

const buildDescription = (payload: ReportPayload): string => {
  const items = payload.report?.rationale || [];
  if (items.length > 0) return items.map((item) => item.text).join('；');
  return payload.is_tampered ? '检测判定为篡改内容，详见仲裁指标。' : '检测未发现篡改特征，详见仲裁指标。';
};

const ReportDetailPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  // 报告全部来自 GET /v1/report/{report_id}：无 mock、无兜底假数据
  const [reportData, setReportData] = useState<ReportData | null>(null);
  const [payload, setPayload] = useState<ReportPayload | null>(null);
  const [chain, setChain] = useState<ChainStep[]>([]);
  const [loadError, setLoadError] = useState('');
  const [isLoading, setIsLoading] = useState(true);

  const reportId = searchParams.get('report_id');

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '检测报告详情 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 加载报告：404 -> “报告不存在”；其他错误显示错误码；不回落任何演示数据
  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      if (!reportId) {
        setReportData(null);
        setPayload(null);
        setChain([]);
        setLoadError('未指定报告 ID（缺少 report_id 查询参数）');
        setIsLoading(false);
        return;
      }
      setIsLoading(true);
      setLoadError('');
      try {
        const result = await getReport(reportId, 'json');
        if (typeof result === 'string') {
          throw new ApiError('报告格式不支持', { code: 500 });
        }
        if (cancelled) return;
        const raw = result.report;
        setPayload(result);
        setChain(Array.isArray(result.chain_json) ? result.chain_json : []);
        setReportData({
          id: result.report_id,
          contentType: contentTypeLabel(raw?.content_type),
          submitTime: result.created_at,
          completeTime: raw?.created_at || result.created_at,
          verdict: verdictLabel(result.verdict),
          // 接口 confidence 是 number，页面内转字符串显示
          confidence: typeof result.confidence === 'number' ? `${result.confidence}%` : '—',
          description: buildDescription(result),
          fileName: raw?.filename || '',
          fileSize: typeof raw?.file_bytes === 'number' ? formatBytes(raw.file_bytes) : '',
          duration: '',
        });
      } catch (error) {
        if (cancelled) return;
        setReportData(null);
        setPayload(null);
        setChain([]);
        if (error instanceof ApiError) {
          setLoadError(error.code === 404 ? '报告不存在' : `报告加载失败：${error.message}（${error.code}）`);
        } else {
          setLoadError('报告加载失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态');
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, [reportId]);

  // 移动端菜单切换
  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  // 下载PDF：后端 PDF 导出未启用（X-16），明确提示而不是假装可用
  const handleDownloadPdf = () => {
    alert('PDF 导出未启用（X-16）：请下载 HTML 报告，或用浏览器“打印”另存为 PDF');
  };

  // 下载HTML报告：真实调用 GET /v1/report/{id}?format=html
  const handleDownloadHtml = async () => {
    if (!reportId) return;
    try {
      const html = await getReport(reportId, 'html');
      if (typeof html !== 'string') throw new Error('HTML 报告格式异常');
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `dg-report-${reportId}.html`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      alert(
        error instanceof ApiError
          ? `HTML 报告下载失败：${error.message}（${error.code}）`
          : 'HTML 报告下载失败：网络错误'
      );
    }
  };

  // 打印报告
  const handlePrintReport = () => {
    window.print();
  };

  // 申请异议
  const handleObjection = () => {
    if (!reportId) return;
    navigate(`/objection-handle?report_id=${reportId}`);
  };

  // 申请专家复核
  const handleExpertReview = () => {
    if (!reportId) return;
    navigate(`/objection-handle?report_id=${reportId}&type=expert_review`);
  };

  // 获取结果样式类（按报告结论取色）
  const getResultStyles = (verdict: string) => {
    if (verdict === '伪造内容') {
      return {
        verdictClass: 'text-2xl font-bold text-danger mb-1',
        containerClass: 'bg-gradient-to-r from-danger/5 to-danger/10 rounded-xl p-6 border border-danger/20',
        confidenceClass: `${styles.confidenceLow} text-white px-4 py-2 rounded-lg font-bold text-lg`
      };
    } else if (verdict === '可疑内容') {
      return {
        verdictClass: 'text-2xl font-bold text-warning mb-1',
        containerClass: 'bg-gradient-to-r from-warning/5 to-warning/10 rounded-xl p-6 border border-warning/20',
        confidenceClass: `${styles.confidenceMedium} text-white px-4 py-2 rounded-lg font-bold text-lg`
      };
    }
    return {
      verdictClass: 'text-2xl font-bold text-success mb-1',
      containerClass: 'bg-gradient-to-r from-success/5 to-success/10 rounded-xl p-6 border border-success/20',
      confidenceClass: `${styles.confidenceHigh} text-white px-4 py-2 rounded-lg font-bold text-lg`
    };
  };

  const resultStyles = getResultStyles(reportData?.verdict || '');
  const reportDetail = payload?.report;
  const reportImages: Record<string, EvidenceImage> = reportDetail?.evidence?.images || {};
  const reportBoxes: Box[] = reportDetail?.evidence?.boxes || [];

  return (
    <div className={styles.pageWrapper}>
      {/* 顶部导航栏 */}
      <header className="fixed top-0 left-0 right-0 bg-white shadow-sm z-50 h-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            {/* Logo */}
            <div className="flex items-center">
              <div className="flex-shrink-0">
                <div className="flex items-center space-x-3">
                  <div className="w-8 h-8 bg-gradient-to-br from-primary to-secondary rounded-lg flex items-center justify-center">
                    <i className="fas fa-shield-alt text-white text-sm"></i>
                  </div>
                  <span className="text-xl font-bold text-text-primary">DeepGuardian</span>
                </div>
              </div>
            </div>
            
            {/* 主导航菜单 */}
            <nav className="hidden md:flex items-center space-x-8">
              <Link to="/home" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>首页</Link>
              <Link to="/free-detect" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>免费检测</Link>
              <Link to="/smart-consult" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>智能咨询</Link>
              <Link to="/solution" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>解决方案</Link>
              <Link to="/tech-adv" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>技术优势</Link>
              <Link to="/pricing" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>定价</Link>
              <Link to="/api-doc" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>API文档</Link>
              <Link to="/about-us" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>关于我们</Link>
            </nav>
            
            {/* 用户操作区 */}
            <div className="flex items-center space-x-4">
              <button className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors">
                <i className="fas fa-search"></i>
              </button>
              <Link to="/login" className={`text-text-secondary hover:text-primary ${styles.navLink}`}>登录</Link>
              <Link to="/register" className={`${styles.btnPrimary} text-white px-4 py-2 rounded-lg font-medium`}>注册</Link>
            </div>
            
            {/* 移动端菜单按钮 */}
            <button 
              onClick={handleMobileMenuToggle}
              className="md:hidden p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100"
            >
              <i className="fas fa-bars"></i>
            </button>
          </div>
        </div>
      </header>

      {/* 左侧菜单 */}
      <aside className={`fixed left-0 top-16 bottom-0 w-60 bg-white shadow-sm z-40 transform transition-transform duration-300 ${isMobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}`}>
        <div className="p-4">
          <nav className="space-y-2">
            <Link to="/home" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-home w-5"></i>
              <span>首页</span>
            </Link>
            <Link to="/free-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-search w-5"></i>
              <span>免费检测</span>
            </Link>
            <Link to="/smart-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-comments w-5"></i>
              <span>智能咨询</span>
            </Link>
            <Link to="/enterprise-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-building w-5"></i>
              <span>企业方案</span>
            </Link>
            <Link to="/judicial-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-balance-scale w-5"></i>
              <span>司法检测</span>
            </Link>
            <Link to="/user-center" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
              <i className="fas fa-user w-5"></i>
              <span>个人中心</span>
            </Link>
            <Link to="/api-manage" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-code w-5"></i>
              <span>API管理</span>
            </Link>
          </nav>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="ml-60 mt-16 min-h-screen">
        {/* 页面头部 */}
        <section className="bg-white border-b border-border-light py-6">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-2xl font-bold text-text-primary">检测报告详情</h1>
                <nav className="mt-1">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className={`hover:text-primary ${styles.navLink}`}>首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li><Link to="/user-center" className={`hover:text-primary ${styles.navLink}`}>个人中心</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">检测报告详情</li>
                  </ol>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 报告内容区 */}
        <section className="py-8">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            {isLoading && (
              <div className="bg-white rounded-2xl shadow-card p-8 mb-8 text-sm text-text-secondary">
                正在加载报告…
              </div>
            )}

            {loadError && !isLoading && (
              <div className="bg-white rounded-2xl shadow-card p-8 mb-8 border border-danger/20">
                <h2 className="text-xl font-bold text-danger mb-2">报告不存在或加载失败</h2>
                <p className="text-sm text-text-secondary">{loadError}</p>
                <p className="text-sm text-text-secondary mt-2">
                  本页不使用演示数据兜底；请确认后端 /v1/report/{'{'}report_id{'}'} 返回 code=0。
                </p>
              </div>
            )}

            {reportData && payload && (
              <>
            {/* 报告概览 */}
            <div className="bg-white rounded-2xl shadow-card p-8 mb-8 animate-fade-in">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-bold text-text-primary">报告概览</h2>
                <div className="px-4 py-2 bg-success/10 text-success rounded-lg font-medium">
                  <i className="fas fa-check-circle mr-2"></i>
                  已完成
                </div>
              </div>
              
              <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6 mb-6">
                <div className="bg-bg-secondary rounded-xl p-4">
                  <div className="text-sm text-text-secondary mb-1">报告ID</div>
                  <div className="font-semibold text-text-primary">{reportData?.id}</div>
                </div>
                <div className="bg-bg-secondary rounded-xl p-4">
                  <div className="text-sm text-text-secondary mb-1">内容类型</div>
                  <div className="font-semibold text-text-primary">
                    <i className={`fas ${reportData?.contentType === '视频文件' ? 'fa-video text-tertiary' : 'fa-image text-primary'} mr-2`}></i>
                    {reportData?.contentType}
                  </div>
                </div>
                <div className="bg-bg-secondary rounded-xl p-4">
                  <div className="text-sm text-text-secondary mb-1">提交时间</div>
                  <div className="font-semibold text-text-primary">{reportData?.submitTime}</div>
                </div>
                <div className="bg-bg-secondary rounded-xl p-4">
                  <div className="text-sm text-text-secondary mb-1">完成时间</div>
                  <div className="font-semibold text-text-primary">{reportData?.completeTime}</div>
                </div>
              </div>
              
              {/* 总体检测结果 */}
              <div className={resultStyles.containerClass}>
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-bold text-text-primary">总体检测结果</h3>
                  <div className={resultStyles.confidenceClass}>
                    置信度: {reportData?.confidence}
                  </div>
                </div>
                <div className="flex items-center space-x-4">
                  <div
                    className={`w-16 h-16 ${
                      reportData?.verdict === '伪造内容'
                        ? 'bg-danger/10'
                        : reportData?.verdict === '可疑内容'
                        ? 'bg-warning/10'
                        : 'bg-success/10'
                    } rounded-full flex items-center justify-center`}
                  >
                    <i
                      className={`fas ${
                        reportData?.verdict === '伪造内容'
                          ? 'fa-exclamation-triangle text-danger'
                          : reportData?.verdict === '可疑内容'
                          ? 'fa-question text-warning'
                          : 'fa-check text-success'
                      } text-2xl`}
                    ></i>
                  </div>
                  <div>
                    <div className={resultStyles.verdictClass}>{reportData?.verdict}</div>
                    <div className="text-text-secondary">
                      {reportData?.description}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* 原始内容预览 */}
            <div className={`bg-white rounded-2xl shadow-card p-8 mb-8 ${styles.fadeInDelay1}`}>
              <h2 className="text-xl font-bold text-text-primary mb-6">原始内容预览</h2>
              <div className="bg-bg-secondary rounded-xl p-6">
                {reportImages.original ? (
                  <div className="mb-4">
                    <ImageLayer
                      original={reportImages.original.url}
                      overlay={reportImages.deep_heatmap?.url || reportImages.deep_overlay?.url}
                      opacity={0.65}
                      boxes={reportBoxes}
                    />
                  </div>
                ) : (
                  <div className="aspect-video bg-bg-secondary rounded-lg flex items-center justify-center mb-4 text-sm text-text-secondary">
                    报告未包含原图证据
                  </div>
                )}
                <div className="grid md:grid-cols-3 gap-4 text-sm">
                  <div>
                    <span className="text-text-secondary">文件名:</span>
                    <span className="text-text-primary font-medium ml-1">{reportData?.fileName}</span>
                  </div>
                  <div>
                    <span className="text-text-secondary">文件大小:</span>
                    <span className="text-text-primary font-medium ml-1">{reportData?.fileSize}</span>
                  </div>
                  {reportData?.duration && (
                    <div>
                      <span className="text-text-secondary">时长:</span>
                      <span className="text-text-primary font-medium ml-1">{reportData?.duration}</span>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* 详细分析：证据图层 + 仲裁指标，全部来自 report 段 */}
            <div className={`bg-white rounded-2xl shadow-card p-8 mb-8 ${styles.fadeInDelay2}`}>
              <h2 className="text-xl font-bold text-text-primary mb-6">证据与仲裁指标</h2>
              {reportImages.original && (
                <div className="mb-6">
                  <ImageLayer
                    original={reportImages.original.url}
                    overlay={reportImages.deep_heatmap?.url || reportImages.deep_overlay?.url}
                    opacity={0.65}
                    boxes={reportBoxes}
                  />
                </div>
              )}
              <MetricPanel metrics={reportDetail?.metrics} rationale={reportDetail?.rationale} />
            </div>

            {/* 证据链信息：逐条渲染 report.chain_json 的 step/at/sha256 */}
            {chain.length > 0 && (
              <div className={`bg-white rounded-2xl shadow-card p-8 mb-8 ${styles.fadeInDelay3}`}>
                <h2 className="text-xl font-bold text-text-primary mb-6">证据链信息</h2>
                <div className="space-y-4">
                  {chain.map((step, index) => (
                    <div key={`chain-${index}-${step.step}`} className={styles.evidenceChainItem}>
                      <div className="flex items-center mb-2">
                        <div className="w-8 h-8 bg-primary/10 rounded-full flex items-center justify-center mr-3">
                          <span className="text-primary font-bold text-sm">{index + 1}</span>
                        </div>
                        <h3 className="font-semibold text-text-primary">{step.step || '未命名步骤'}</h3>
                        <div className="ml-auto text-sm text-text-secondary">{step.at || '—'}</div>
                      </div>
                      <p className="text-sm text-text-secondary ml-11 break-all">
                        哈希：<code className="bg-bg-secondary px-2 py-1 rounded text-xs">
                          {step.sha256 || step.report_sha256 || '—'}
                        </code>
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

              </>
            )}
          </div>
        </section>

        {/* 操作按钮区 */}
        <section className="bg-white border-t border-border-light py-6">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex flex-col sm:flex-row gap-4 justify-between items-center">
              <div className="flex flex-col sm:flex-row gap-4">
                <button 
                  onClick={handleDownloadPdf}
                  className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium flex items-center`}
                >
                  <i className="fas fa-download mr-2"></i>
                  下载PDF报告
                </button>
                <button 
                  onClick={handleDownloadHtml}
                  className="bg-white text-primary border-2 border-primary px-6 py-3 rounded-lg font-medium hover:bg-primary hover:text-white transition-colors flex items-center"
                >
                  <i className="fas fa-file-alt mr-2"></i>
                  下载HTML报告
                </button>
                <button 
                  onClick={handlePrintReport}
                  className="bg-white text-text-secondary border border-border-light px-6 py-3 rounded-lg font-medium hover:bg-bg-secondary transition-colors flex items-center"
                >
                  <i className="fas fa-print mr-2"></i>
                  打印报告
                </button>
              </div>
              <div className="flex gap-4">
                <button 
                  onClick={handleObjection}
                  className="bg-white text-warning border-2 border-warning px-6 py-3 rounded-lg font-medium hover:bg-warning hover:text-white transition-colors flex items-center"
                >
                  <i className="fas fa-exclamation-triangle mr-2"></i>
                  申请异议
                </button>
                <button 
                  onClick={handleExpertReview}
                  className="bg-white text-secondary border-2 border-secondary px-6 py-3 rounded-lg font-medium hover:bg-secondary hover:text-white transition-colors flex items-center"
                >
                  <i className="fas fa-user-graduate mr-2"></i>
                  申请专家复核
                </button>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};

export default ReportDetailPage;

