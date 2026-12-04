import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { DeskShell } from '../../components/AppShell';
import { Btn, Pill } from '../../design/ui';
import { ApiError, request } from '../../services/api';
import type { FormData, ObjectionData } from './types';

type Tone = 'forged' | 'suspect' | 'clear' | 'muted';

interface ObjectionRow {
  objection_id: string;
  report_id: string;
  contact_method: string;
  contact_info: string;
  reason: string;
  status: string;
  reply: string | null;
  created_at: string;
  handled_at?: string | null;
}

const STATUS_TEXT: Record<ObjectionData['status'], string> = {
  pending: '待处理',
  processing: '处理中',
  completed: '已完成',
};

const STATUS_TONE: Record<ObjectionData['status'], Tone> = {
  pending: 'muted',
  processing: 'suspect',
  completed: 'clear',
};

const CONTACT_LABEL: Record<string, string> = {
  email: '邮箱',
  phone: '电话',
  both: '邮箱和电话',
};

const CONTACT_OPTIONS = [
  { value: '', label: '请选择联系方式' },
  { value: 'email', label: '邮箱' },
  { value: 'phone', label: '电话' },
  { value: 'both', label: '邮箱和电话' },
];

// 异议接口没有独立的“处理结果/复核结论”字段，未返回前显示待处理，不推测
const mapStatus = (status: string): ObjectionData['status'] => {
  if (status === 'processing' || status === 'completed') return status;
  return 'pending';
};

const formatTime = (value?: string | null): string => {
  if (!value) return '—';
  return value.replace('T', ' ').slice(0, 16);
};

const FIELD: React.CSSProperties = {
  border: '1px solid var(--dg-desk-line)',
  borderRadius: 'var(--dg-r)',
  background: 'transparent',
  color: 'var(--dg-desk-text)',
};

const OPTION: React.CSSProperties = { color: 'var(--dg-ink)', background: 'var(--dg-surface)' };

const PAGE_SIZE = 10;

const ObjectionHandlePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const reviewMode = searchParams.get('type') === 'expert_review';

  // 表单状态（字段与类型沿用 types.ts）
  const [formData, setFormData] = useState<FormData>({
    reportId: '',
    contactMethod: '',
    contactInfo: '',
    objectionReason: '',
  });

  // 列表：GET /v1/objections（按租户，已落库）；提交走 POST /v1/objection
  const [objections, setObjections] = useState<ObjectionData[]>([]);
  const [selectedObjection, setSelectedObjection] = useState<ObjectionData | null>(null);
  const [listError, setListError] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submissionError, setSubmissionError] = useState('');
  const [showSuccessModal, setShowSuccessModal] = useState(false);
  const [submittedId, setSubmittedId] = useState('');

  // 处理异议（admin 角色；pending -> processing -> completed，completed 必须给 reply）
  const [handleStatus, setHandleStatus] = useState<'processing' | 'completed'>('processing');
  const [handleReply, setHandleReply] = useState('');
  const [handleError, setHandleError] = useState('');
  const [isHandling, setIsHandling] = useState(false);

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '异议处理 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 从 URL 参数预填表单：report_id 来自报告页/司法复核，reason 来自复核理由
  useEffect(() => {
    const reportIdParam = searchParams.get('report_id');
    const reasonParam = searchParams.get('reason');
    if (!reportIdParam && !reasonParam) return;
    setFormData((prev) => ({
      ...prev,
      reportId: reportIdParam || prev.reportId,
      objectionReason: reasonParam || prev.objectionReason,
    }));
  }, [searchParams]);

  const mapRow = (row: ObjectionRow): ObjectionData => {
    const status = mapStatus(row.status);
    return {
      id: row.objection_id,
      reportId: row.report_id,
      submitTime: formatTime(row.created_at),
      status,
      statusText: STATUS_TEXT[status],
      reason: row.reason,
      contactMethod: CONTACT_LABEL[row.contact_method] ?? row.contact_method,
      contactInfo: row.contact_info,
      reply: row.reply,
      handledAt: formatTime(row.handled_at),
    };
  };

  const loadObjections = async () => {
    try {
      const res = await request<{ items: ObjectionRow[]; total: number }>('/v1/objections?limit=200', { method: 'GET' });
      const items = res.items.map(mapRow);
      setObjections(items);
      setListError('');
      setSelectedObjection((prev) => (prev ? items.find((item) => item.id === prev.id) || null : null));
    } catch (error) {
      setListError(error instanceof ApiError ? `加载失败：${error.message}（${error.code}）` : '加载失败：网络错误');
    }
  };

  useEffect(() => {
    void loadObjections();
  }, []);

  const filteredObjections = searchTerm
    ? objections.filter((obj) => {
        const q = searchTerm.trim().toLowerCase();
        return [obj.id, obj.reportId, obj.statusText, obj.reason]
          .some((value) => value.toLowerCase().includes(q));
      })
    : objections;

  const totalPages = Math.max(1, Math.ceil(filteredObjections.length / PAGE_SIZE));
  const safePage = Math.min(currentPage, totalPages);
  const startIndex = (safePage - 1) * PAGE_SIZE;
  const currentPageData = filteredObjections.slice(startIndex, startIndex + PAGE_SIZE);
  const rangeStart = filteredObjections.length === 0 ? 0 : startIndex + 1;
  const rangeEnd = Math.min(safePage * PAGE_SIZE, filteredObjections.length);

  const handleInputChange = (field: keyof FormData, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleFormReset = () => {
    setFormData({ reportId: '', contactMethod: '', contactInfo: '', objectionReason: '' });
    setSubmissionError('');
  };

  // 提交：POST /v1/objection（网关现有路由），参数 report_id / contact_method / contact_info / reason
  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.reportId || !formData.contactMethod || !formData.contactInfo || !formData.objectionReason) {
      setSubmissionError('请填写完整的异议信息：报告 ID、联系方式、联系信息与异议理由均为必填。');
      return;
    }

    setSubmissionError('');
    setIsSubmitting(true);
    try {
      const row = await request<ObjectionRow>('/v1/objection', {
        method: 'POST',
        json: {
          report_id: formData.reportId.trim(),
          contact_method: formData.contactMethod,
          contact_info: formData.contactInfo.trim(),
          reason: formData.objectionReason.trim(),
        },
      });
      setSubmittedId(row.objection_id);
      await loadObjections();
      setSelectedObjection(mapRow(row));
      setSearchTerm('');
      setCurrentPage(1);
      setShowSuccessModal(true);
      handleFormReset();
    } catch (error) {
      setSubmissionError(
        error instanceof ApiError
          ? `提交失败：${error.message}（${error.code}）`
          : '提交失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSearch = () => {
    setCurrentPage(1);
  };

  const handleSearchKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleSearch();
    }
  };

  const handlePageChange = (page: number) => {
    if (page >= 1 && page <= totalPages) setCurrentPage(page);
  };

  const handleObjectionSubmit = async () => {
    if (!selectedObjection) return;
    if (handleStatus === 'completed' && !handleReply.trim()) {
      setHandleError('标记完成需要填写处理回复。');
      return;
    }
    setHandleError('');
    setIsHandling(true);
    try {
      await request<ObjectionRow>('/v1/objection/' + selectedObjection.id, {
        method: 'POST',
        json: { status: handleStatus, reply: handleReply.trim() || null },
      });
      await loadObjections();
      setHandleReply('');
    } catch (error) {
      setHandleError(
        error instanceof ApiError
          ? `处理失败：${error.message}（${error.code}）`
          : '处理失败：网络错误'
      );
    } finally {
      setIsHandling(false);
    }
  };

  const handleViewDetail = (objectionId: string) => {
    const objection = objections.find((obj) => obj.id === objectionId);
    if (objection) setSelectedObjection(objection);
  };

  const handleCloseSuccessModal = () => {
    setShowSuccessModal(false);
  };

  return (
    <DeskShell
      title="异议处理"
      meta="异议受理 · 处置回复 · 落库列表　｜　GET /v1/objections · POST /v1/objection · POST /v1/objection/:id"
      actions={<Btn to="/user-center" variant="outline-invert" size="sm">检测记录</Btn>}
    >
      <div className="grid gap-6 xl:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
        {/* 左：异议记录列表 */}
        <section className="dg-card flex min-w-0 flex-col">
          <div className="border-b px-5 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <div className="flex items-baseline justify-between gap-3">
              <div>
                <div className="dg-label">异议 / 复核 · OBJECTIONS</div>
                <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>记录列表</h2>
              </div>
              <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                {filteredObjections.length} 条
              </span>
            </div>

            <div className="mt-3 flex items-center gap-2">
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                onKeyDown={handleSearchKeyPress}
                placeholder="搜索异议号 / 报告号 / 状态"
                aria-label="搜索异议记录"
                className="h-9 min-w-0 flex-1 bg-transparent px-3 text-[12px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                style={FIELD}
              />
              <Btn variant="outline-invert" size="sm" onClick={handleSearch}>查询</Btn>
            </div>
          </div>

          <div className="min-h-[180px] flex-1">
            {currentPageData.length === 0 ? (
              <div className="m-4 border border-dashed px-4 py-8 text-center" style={{ borderColor: 'var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}>
                <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>
                  {objections.length === 0 ? '暂无异议记录' : '当前搜索没有命中记录'}
                </p>
                <p className="mt-1.5 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {listError
                    ? listError
                    : objections.length === 0
                      ? '异议经 POST /v1/objection 落库后出现在这里；列表来自 GET /v1/objections（按租户）。'
                      : '换一个关键词再试。'}
                </p>
              </div>
            ) : (
              currentPageData.map((objection) => {
                const active = selectedObjection?.id === objection.id;
                return (
                  <button
                    key={objection.id}
                    type="button"
                    onClick={() => handleViewDetail(objection.id)}
                    className="block w-full border-b px-5 py-3 text-left"
                    style={{
                      borderColor: 'var(--dg-desk-line)',
                      borderLeft: '2px solid ' + (active ? 'var(--dg-desk-accent)' : 'transparent'),
                      background: active ? 'rgba(216,162,74,0.07)' : 'transparent',
                    }}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span
                        className="dg-num min-w-0 truncate text-[12px]"
                        title={objection.reportId}
                        style={{ color: 'var(--dg-desk-text)' }}
                      >
                        {objection.reportId}
                      </span>
                      <Pill tone={STATUS_TONE[objection.status]}>{objection.statusText}</Pill>
                    </div>
                    <div className="mt-1 flex items-center justify-between gap-3">
                      <span className="dg-num truncate text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                        {objection.id}
                      </span>
                      <span className="dg-num whitespace-nowrap text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                        {objection.submitTime}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>

          <div
            className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3"
            style={{ borderColor: 'var(--dg-desk-line)' }}
          >
            <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              显示 {rangeStart}–{rangeEnd} 条 / 共 {filteredObjections.length} 条
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => handlePageChange(safePage - 1)}
                disabled={safePage <= 1}
                className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
                style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
              >
                上一页
              </button>
              {Array.from({ length: totalPages }, (_, index) => index + 1).map((page) => (
                <button
                  key={page}
                  type="button"
                  onClick={() => handlePageChange(page)}
                  className="dg-num h-7 min-w-[28px] px-2 text-[11.5px]"
                  style={{
                    border: '1px solid var(--dg-desk-line)',
                    borderRadius: 'var(--dg-r)',
                    background: page === safePage ? 'var(--dg-desk-accent)' : 'transparent',
                    color: page === safePage ? 'var(--dg-desk)' : 'var(--dg-desk-text-2)',
                  }}
                >
                  {page}
                </button>
              ))}
              <button
                type="button"
                onClick={() => handlePageChange(safePage + 1)}
                disabled={safePage >= totalPages}
                className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
                style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
              >
                下一页
              </button>
            </div>
          </div>
        </section>

        {/* 右：详情 + 提交表单 */}
        <div className="min-w-0">
          <section className="dg-card">
            <div
              className="flex items-start justify-between gap-3 border-b px-6 py-4"
              style={{ borderColor: 'var(--dg-desk-line)' }}
            >
              <div>
                <div className="dg-label">详情 · DETAIL</div>
                <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>
                  {selectedObjection ? selectedObjection.reportId : '异议记录详情'}
                </h2>
              </div>
              {selectedObjection ? (
                <Pill tone={STATUS_TONE[selectedObjection.status]}>{selectedObjection.statusText}</Pill>
              ) : null}
            </div>

            {selectedObjection ? (
              <div>
                <dl>
                  {([
                    ['异议号', selectedObjection.id, true],
                    ['提交时间', selectedObjection.submitTime, true],
                    ['联系方式', selectedObjection.contactMethod, false],
                    ['联系信息', selectedObjection.contactInfo, false],
                  ] as Array<[string, string, boolean]>).map(([label, value, mono]) => (
                    <div
                      key={String(label)}
                      className="grid grid-cols-[92px_minmax(0,1fr)] items-baseline gap-4 border-b px-6 py-2.5"
                      style={{ borderColor: 'var(--dg-desk-line)' }}
                    >
                      <dt className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
                      <dd
                        className={(mono ? 'dg-num ' : '') + 'min-w-0 truncate text-[12px]'}
                        title={String(value)}
                        style={{ color: 'var(--dg-desk-text)' }}
                      >
                        {value}
                      </dd>
                    </div>
                  ))}
                  <div
                    className="grid grid-cols-[92px_minmax(0,1fr)] items-baseline gap-4 border-b px-6 py-2.5"
                    style={{ borderColor: 'var(--dg-desk-line)' }}
                  >
                    <dt className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>关联报告</dt>
                    <dd className="min-w-0 truncate text-[12px]">
                      <Link
                        to={'/report-detail?report_id=' + selectedObjection.reportId}
                        className="dg-num underline decoration-1 underline-offset-2"
                        style={{ color: 'var(--dg-desk-text)' }}
                      >
                        {selectedObjection.reportId}
                      </Link>
                    </dd>
                  </div>
                  <div
                    className="grid grid-cols-[92px_minmax(0,1fr)] items-baseline gap-4 border-b px-6 py-2.5"
                    style={{ borderColor: 'var(--dg-desk-line)' }}
                  >
                    <dt className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>处理时间</dt>
                    <dd className="dg-num text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{selectedObjection.handledAt}</dd>
                  </div>
                </dl>

                <div className="border-b px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
                  <div className="dg-label">异议理由 · REASON</div>
                  <p
                    className="mt-2 whitespace-pre-wrap text-[12.5px] leading-relaxed"
                    style={{ color: 'var(--dg-desk-text)' }}
                  >
                    {selectedObjection.reason}
                  </p>
                </div>

                <div className="px-6 py-4">
                  <div className="dg-label">处理回复 · REPLY</div>
                  {selectedObjection.reply ? (
                    <p className="mt-2 whitespace-pre-wrap text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                      {selectedObjection.reply}
                    </p>
                  ) : (
                    <p className="mt-2 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                      尚无回复。完成处置时必须给出回复（POST /v1/objection/&lt;id&gt;，admin 角色）。
                    </p>
                  )}
                </div>

                <div className="border-t px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
                  <div className="dg-label">处置 · HANDLE（admin）</div>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <select
                      value={handleStatus}
                      onChange={(e) => setHandleStatus(e.target.value as 'processing' | 'completed')}
                      aria-label="异议处置状态"
                      className="h-9 px-2 text-[12px] outline-none"
                      style={FIELD}
                    >
                      <option value="processing" style={OPTION}>转处理中</option>
                      <option value="completed" style={OPTION}>标记完成（需回复）</option>
                    </select>
                    <input
                      type="text"
                      value={handleReply}
                      onChange={(e) => setHandleReply(e.target.value)}
                      placeholder="处理结论 / 回复（完成时必填）"
                      aria-label="处理回复"
                      className="h-9 min-w-0 flex-1 bg-transparent px-3 text-[12px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                      style={FIELD}
                    />
                    <Btn variant="outline-invert" size="sm" onClick={handleObjectionSubmit} disabled={isHandling} className="disabled:opacity-60">
                      {isHandling ? '提交中…' : '提交处理'}
                    </Btn>
                  </div>
                  {handleError ? (
                    <p className="mt-2 text-[12px] leading-relaxed" style={{ color: 'var(--dg-forged)' }}>{handleError}</p>
                  ) : null}
                </div>
              </div>
            ) : (
              <div className="px-6 py-10 text-center">
                <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>从左侧选择一条异议记录查看详情</p>
                <p className="mx-auto mt-1.5 max-w-[440px] text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                  列表来自 GET /v1/objections；处置结果由 admin 通过 POST /v1/objection/:id 写入，完成时需给出回复。
                </p>
              </div>
            )}
          </section>

          <section className="dg-card mt-6">
            <div
              className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4"
              style={{ borderColor: 'var(--dg-desk-line)' }}
            >
              <div>
                <div className="dg-label">提交 · FILE</div>
                <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>
                  {reviewMode ? '提交复核 / 异议申请' : '提交异议申请'}
                </h2>
              </div>
              <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                POST /v1/objection
              </span>
            </div>

            <form onSubmit={handleFormSubmit} className="px-6 py-5">
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label htmlFor="report-id" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    报告 ID <span style={{ color: 'var(--dg-desk-text)' }}>*</span>
                  </label>
                  <input
                    type="text"
                    id="report-id"
                    value={formData.reportId}
                    onChange={(e) => handleInputChange('reportId', e.target.value)}
                    placeholder="要异议的报告 ID"
                    required
                    className="mt-1.5 h-10 w-full px-3 text-[12.5px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                    style={FIELD}
                  />
                </div>

                <div>
                  <label htmlFor="contact-method" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    联系方式 <span style={{ color: 'var(--dg-desk-text)' }}>*</span>
                  </label>
                  <select
                    id="contact-method"
                    value={formData.contactMethod}
                    onChange={(e) => handleInputChange('contactMethod', e.target.value)}
                    required
                    className="mt-1.5 h-10 w-full px-2 text-[12.5px] outline-none"
                    style={FIELD}
                  >
                    {CONTACT_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value} style={OPTION}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="mt-4">
                <label htmlFor="contact-info" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  联系信息 <span style={{ color: 'var(--dg-desk-text)' }}>*</span>
                </label>
                <input
                  type="text"
                  id="contact-info"
                  value={formData.contactInfo}
                  onChange={(e) => handleInputChange('contactInfo', e.target.value)}
                  placeholder="邮箱地址或手机号码"
                  required
                  className="mt-1.5 h-10 w-full px-3 text-[12.5px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                  style={FIELD}
                />
              </div>

              <div className="mt-4">
                <label htmlFor="objection-reason" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                  异议理由 <span style={{ color: 'var(--dg-desk-text)' }}>*</span>
                </label>
                <textarea
                  id="objection-reason"
                  rows={5}
                  value={formData.objectionReason}
                  onChange={(e) => handleInputChange('objectionReason', e.target.value)}
                  placeholder="具体疑点与依据：改在哪、凭什么、期望的复核方式…"
                  required
                  className="mt-1.5 w-full resize-none px-3 py-2 text-[12.5px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                  style={FIELD}
                />
              </div>

              {submissionError ? (
                <p
                  className="mt-3 border-l-2 pl-3 text-[12px] leading-relaxed"
                  style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}
                >
                  {submissionError}
                </p>
              ) : null}

              <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t pt-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
                <p className="max-w-[520px] text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                  {reviewMode
                    ? '来自报告页的专家复核入口：网关没有独立的复核接口，提交按异议受理（status=pending）。'
                    : '提交经网关 POST /v1/objection 受理，参数 report_id / contact_method / contact_info / reason；需登录态或 API Key。'}
                </p>
                <div className="flex items-center gap-2">
                  <Btn variant="outline-invert" size="sm" onClick={handleFormReset} disabled={isSubmitting} className="disabled:opacity-60">重置</Btn>
                  <Btn type="submit" variant="invert" size="sm" disabled={isSubmitting} className="disabled:opacity-60">
                    {isSubmitting ? '提交中…' : '提交异议'}
                  </Btn>
                </div>
              </div>
            </form>
          </section>

          <p className="mt-4 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
            异议记录落库并可跨会话查看；状态流转 pending → processing → completed，completed 必须带回复。处置接口需要 admin 角色，其余角色调用返回 403。
          </p>
        </div>
      </div>

      {/* 受理成功 */}
      {showSuccessModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(6,10,14,0.72)' }}>
          <div
            className="w-full max-w-sm p-6"
            style={{ background: 'var(--dg-desk-2)', border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}
          >
            <div className="dg-label">受理 · ACCEPTED</div>
            <h3 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>异议已登记</h3>
            <p className="mt-2 text-[12px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              网关已返回 objection_id，状态 status=pending；处置由 admin 在详情区提交，完成后状态与回复会同步到列表。
            </p>
            <p className="dg-num mt-3 truncate text-[11px]" style={{ color: 'var(--dg-desk-text)' }}>
              {submittedId}
            </p>
            <div className="mt-5 flex justify-end">
              <Btn variant="invert" size="sm" onClick={handleCloseSuccessModal}>确定</Btn>
            </div>
          </div>
        </div>
      ) : null}
    </DeskShell>
  );
};

export default ObjectionHandlePage;
