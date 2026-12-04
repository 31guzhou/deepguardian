interface Props {
  open: boolean;
}

export default function RegisterSuccessModal({ open }: Props) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center px-4">
      <div className="absolute inset-0" style={{ background: 'rgba(14,21,27,0.5)' }} />
      <div className="dg-card relative w-[380px] max-w-full p-7">
        <div className="dg-label">注册 · 本地提交</div>
        <h3 className="dg-h3 mt-2">字段校验已通过</h3>
        <p className="dg-small mt-3">
          注册接口未接入（未实现 · 501）：本次提交不会写入后端，也不会创建账号。3 秒后前往个人中心。
        </p>
        <div className="mt-5 border-t pt-3" style={{ borderColor: 'var(--dg-line)' }}>
          <p className="dg-num text-[10.5px]" style={{ color: 'var(--dg-ink-3)' }}>→ /user-center · 3 秒</p>
        </div>
      </div>
    </div>
  );
}