/**
 * 口径阻断上报（I4/I8）：prod 静默渲染 fallback 时把 claim 回报后端 `/v1/client-error`。
 * dev/test 不发送（避免测试与本地开发制造噪声）。
 */
import { apiUrl } from '../shared/api/http';

export function reportClaimBlocked(claim: string): void {
  if (import.meta.env.DEV) return;
  const payload = JSON.stringify({ kind: 'claim_blocked', claim, path: location.pathname });
  try {
    if (typeof navigator.sendBeacon === 'function') {
      navigator.sendBeacon(apiUrl('/v1/client-error'), new Blob([payload], { type: 'application/json' }));
      return;
    }
    void fetch(apiUrl('/v1/client-error'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: payload,
      keepalive: true,
    });
  } catch {
    /* 上报失败不能影响页面 */
  }
}