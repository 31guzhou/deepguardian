import { Btn } from '../../design/ui';

interface RemoveModalProps {
  currentTaskId: string;
  closeDeleteModal: () => void;
  handleDeleteConfirm: () => void;
}

export const RemoveModal = ({ currentTaskId, closeDeleteModal, handleDeleteConfirm }: RemoveModalProps) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(6,10,14,0.72)' }}>
    <div
      className="w-full max-w-sm p-6"
      style={{ background: 'var(--dg-desk-2)', border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}
    >
      <div className="dg-label">列表 · LIST</div>
      <h3 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>从当前列表移除</h3>
      <p className="mt-2 text-[12px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
        后端暂无任务删除接口；确认后仅从本页列表移除该行，轮询刷新后可能重新出现。
      </p>
      <p className="dg-num mt-3 truncate text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
        TASK {currentTaskId}
      </p>
      <div className="mt-5 flex justify-end gap-2">
        <Btn variant="outline-invert" size="sm" onClick={closeDeleteModal}>取消</Btn>
        <Btn variant="invert" size="sm" onClick={handleDeleteConfirm}>移除</Btn>
      </div>
    </div>
  </div>
);