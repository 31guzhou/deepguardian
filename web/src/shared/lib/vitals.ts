/**
 * Web Vitals 采集（I8）：LCP / CLS / INP 的实验室与 field 底座。
 * - 始终写入 window.__dgVitals，供 E2E/排障读取；
 * - 只有配置 VITE_VITALS_ENDPOINT 时才 sendBeacon；后端 /v1/client-error 未实现，默认不上报。
 */
declare global {
  interface ImportMetaEnv {
    readonly VITE_VITALS_ENDPOINT?: string;
  }
  interface Window {
    __dgVitals?: VitalsState;
  }
}

export interface VitalsState {
  lcp: number;
  cls: number;
  inp: number;
  updatedAt: number;
}

export function initVitals(): void {
  if (typeof window === 'undefined' || window.__dgVitals) return;

  const state: VitalsState = { lcp: 0, cls: 0, inp: 0, updatedAt: Date.now() };
  window.__dgVitals = state;

  new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) state.lcp = Math.max(state.lcp, entry.startTime);
    state.updatedAt = Date.now();
  }).observe({ type: 'largest-contentful-paint', buffered: true });

  new PerformanceObserver((list) => {
    for (const entry of list.getEntries() as Array<PerformanceEntry & { value: number; hadRecentInput: boolean }>) {
      if (!entry.hadRecentInput) state.cls += entry.value;
    }
    state.updatedAt = Date.now();
  }).observe({ type: 'layout-shift', buffered: true });

  new PerformanceObserver((list) => {
    for (const entry of list.getEntries() as Array<PerformanceEntry & { duration: number; interactionId?: number; name: string }>) {
      const interactive = (entry.interactionId ?? 0) > 0 || /^(click|keydown|pointerdown|pointerup)$/.test(entry.name);
      if (interactive) state.inp = Math.max(state.inp, entry.duration);
    }
    state.updatedAt = Date.now();
  }).observe({ type: 'event', buffered: true, durationThreshold: 16 } as PerformanceObserverInit & { durationThreshold: number });

  window.addEventListener('pagehide', () => {
    const endpoint = import.meta.env.VITE_VITALS_ENDPOINT;
    if (!endpoint) return;
    try {
      navigator.sendBeacon(endpoint, JSON.stringify({ ...state, path: location.pathname }));
    } catch {
      /* 上报失败不阻塞卸载 */
    }
  }, { once: true });
}