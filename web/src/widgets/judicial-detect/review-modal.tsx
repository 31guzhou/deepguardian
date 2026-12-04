import type { Dispatch, FormEvent, SetStateAction } from 'react';
import { Btn } from '../../design/ui';
import { FIELD } from './constants';

interface ReviewModalProps {
  currentTaskId: string;
  reviewReason: string;
  setReviewReason: Dispatch<SetStateAction<string>>;
  closeReviewModal: () => void;
  handleReviewSubmit: (event: FormEvent) => void;
}

export const ReviewModal = ({
  currentTaskId,
  reviewReason,
  setReviewReason,
  closeReviewModal,
  handleReviewSubmit,
}: ReviewModalProps) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(6,10,14,0.72)' }}>
    <div
      className="w-full max-w-md p-6"
      style={{ background: 'var(--dg-desk-2)', border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="dg-label">复核 · REVIEW</div>
          <h3 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>申请专家复核</h3>
        </div>
        <button
          type="button"
          onClick={closeReviewModal}
          aria-label="关闭"
          className="text-[15px] leading-none"
          style={{ color: 'var(--dg-desk-text-2)' }}
        >
          ×
        </button>
      </div>
      <form onSubmit={handleReviewSubmit} className="mt-4">
        <input type="hidden" value={currentTaskId} readOnly />
        <label htmlFor="review-reason" className="block text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
          复核理由（必填）
        </label>
        <textarea
          id="review-reason"
          rows={4}
          value={reviewReason}
          onChange={(e) => setReviewReason(e.target.value)}
          placeholder="说明需要复核的疑点与依据…"
          className="mt-1.5 w-full resize-none px-3 py-2 text-[13px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
          style={FIELD}
        />
        <div className="mt-4 flex justify-end gap-2">
          <Btn variant="outline-invert" size="sm" onClick={closeReviewModal}>取消</Btn>
          <Btn type="submit" variant="invert" size="sm">转至异议处理</Btn>
        </div>
      </form>
    </div>
  </div>
);