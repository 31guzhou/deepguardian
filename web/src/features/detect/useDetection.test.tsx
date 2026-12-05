import { describe, it, expect, vi } from 'vitest';
import { renderHook, act, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { useDetection } from './useDetection';
import type { DetectionData } from '../../services/api';

const detectText = vi.fn();
const detectImage = vi.fn();

vi.mock('../../services/api', () => ({
  detectText: (...args: unknown[]) => detectText(...args),
  detectImage: (...args: unknown[]) => detectImage(...args),
  detectAudio: vi.fn(),
  detectVideo: vi.fn(),
  detectDeepfake: vi.fn(),
}));

vi.mock('../../shared/api/http', () => ({
  request: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  ApiError: class ApiError extends Error {},
}));

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <QueryClientProvider client={client}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe('useDetection（能力层）', () => {
  it('自定义算法 → 直接给 501 文案，不发请求', async () => {
    const { result } = renderHook(() => useDetection(), { wrapper });
    act(() => result.current.handleTabChange('custom-algorithm'));
    await act(() => result.current.handleStartDetection());
    expect(result.current.detectError).toContain('501');
    expect(detectImage).not.toHaveBeenCalled();
    expect(detectText).not.toHaveBeenCalled();
  });

  it('文本检测成功 → 结果与历史刷新由 feature 统一处理', async () => {
    detectText.mockResolvedValue({ report_id: 'rpt_feature' } as unknown as DetectionData);
    const { result } = renderHook(() => useDetection(), { wrapper });
    act(() => result.current.handleTabChange('text'));
    act(() => result.current.handleTextChange({ target: { value: '待检文本' } } as never));
    await act(() => result.current.handleStartDetection());
    await waitFor(() => expect(result.current.showDetectionResult).toBe(true));
    expect(result.current.detectionData).toEqual({ report_id: 'rpt_feature' });
    expect(result.current.detectError).toBeNull();
  });
});