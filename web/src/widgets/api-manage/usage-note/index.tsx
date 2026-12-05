interface Props {
  onLogout: () => void;
}

export default function ApiManageUsageNote({ onLogout }: Props) {
  return (
    <p className="mt-4 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
      口径：total / success / failed 来自 GET /v1/stats?range=30d，只统计 status=done 或 failed 的任务；
      series 仅含有调用的日期。日志取 GET /v1/logs?limit=100（admin），筛选按状态码与路径在本地进行。
      使用量预警与通知设置没有后端接口，本页不提供入口；密钥明文只在创建时返回一次，服务端只存 sha256。
      <button
        type="button"
        onClick={onLogout}
        className="ml-2 underline decoration-1 underline-offset-2"
        style={{ color: 'var(--dg-desk-text-2)' }}
      >
        退出登录
      </button>
    </p>
  );
}