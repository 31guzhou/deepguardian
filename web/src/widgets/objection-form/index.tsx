import { useState, useEffect, type FormEvent } from 'react';
import { Btn } from '../../design/ui';
import { FIELD, OPTION } from '../../shared/ui/field';
import { CONTACT_OPTIONS } from '../../entities/objection/view';
import type { SubmitObjectionInput } from '../../entities/objection/queries';

interface Props {
  reportIdParam: string;
  reasonParam: string;
  reviewMode: boolean;
  onSubmit: (values: SubmitObjectionInput) => void;
  isSubmitting: boolean;
  error: string;
}

const EMPTY: SubmitObjectionInput = {
  reportId: '',
  contactMethod: '',
  contactInfo: '',
  reason: '',
};

export default function ObjectionForm({ reportIdParam, reasonParam, reviewMode, onSubmit, isSubmitting, error }: Props) {
  const [values, setValues] = useState<SubmitObjectionInput>({ ...EMPTY, reportId: reportIdParam, reason: reasonParam });

  // URL 参数（报告页/专家复核入口）变化时预填，不覆盖用户已输入内容。
  useEffect(() => {
    if (!reportIdParam && !reasonParam) return;
    setValues((prev) => ({
      ...prev,
      reportId: reportIdParam || prev.reportId,
      reason: reasonParam || prev.reason,
    }));
  }, [reportIdParam, reasonParam]);

  const change = (field: keyof SubmitObjectionInput, value: string) => {
    setValues((prev) => ({ ...prev, [field]: value }));
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    onSubmit(values);
  };

  return (
    <section className="dg-card mt-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
        <div>
          <div className="dg-label">提交 · FILE</div>
          <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>
            {reviewMode ? '提交复核 / 异议申请' : '提交异议申请'}
          </h2>
        </div>
        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>POST /v1/objection</span>
      </div>

      <form onSubmit={submit} className="px-6 py-5">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="report-id" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              报告 ID <span style={{ color: 'var(--dg-desk-text)' }}>*</span>
            </label>
            <input
              type="text"
              id="report-id"
              value={values.reportId}
              onChange={(e) => change('reportId', e.target.value)}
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
              value={values.contactMethod}
              onChange={(e) => change('contactMethod', e.target.value)}
              required
              className="mt-1.5 h-10 w-full px-2 text-[12.5px] outline-none"
              style={FIELD}
            >
              {CONTACT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value} style={OPTION}>{option.label}</option>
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
            value={values.contactInfo}
            onChange={(e) => change('contactInfo', e.target.value)}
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
            value={values.reason}
            onChange={(e) => change('reason', e.target.value)}
            placeholder="具体疑点与依据：改在哪、凭什么、期望的复核方式…"
            required
            className="mt-1.5 w-full resize-none px-3 py-2 text-[12.5px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
            style={FIELD}
          />
        </div>

        {error ? (
          <p className="mt-3 border-l-2 pl-3 text-[12px] leading-relaxed" style={{ borderColor: 'var(--dg-forged)', color: 'var(--dg-desk-text-2)' }}>
            {error}
          </p>
        ) : null}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t pt-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
          <p className="max-w-[520px] text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
            {reviewMode
              ? '来自报告页的专家复核入口：网关没有独立的复核接口，提交按异议受理（status=pending）。'
              : '提交经网关 POST /v1/objection 受理，参数 report_id / contact_method / contact_info / reason；需登录态或 API Key。'}
          </p>
          <div className="flex items-center gap-2">
            <Btn variant="outline-invert" size="sm" onClick={() => setValues({ ...EMPTY })} disabled={isSubmitting} className="disabled:opacity-60">重置</Btn>
            <Btn type="submit" variant="invert" size="sm" disabled={isSubmitting} className="disabled:opacity-60">
              {isSubmitting ? '提交中…' : '提交异议'}
            </Btn>
          </div>
        </div>
      </form>
    </section>
  );
}