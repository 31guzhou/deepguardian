import { describe, it, expect, vi, afterEach } from 'vitest';
import { request, ApiError } from './http';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

afterEach(() => vi.unstubAllGlobals());

describe('shared/api/http（v2 §5.2）', () => {
  it('解包 {code:0,data} 并携带 X-Request-Id', async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ code: 0, message: 'ok', data: { n: 1 } }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(request<{ n: number }>('/v1/ping')).resolves.toEqual({ n: 1 });
    const init = (fetchMock.mock.calls[0] as unknown[])[1] as RequestInit;
    expect((init.headers as Record<string, string>)['X-Request-Id']).toBeTruthy();
  });

  it('code!==0 抛 ApiError 且保留 requestId', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ code: 404, message: 'not_found', request_id: 'rid-1' }, 404)));
    const error = await request('/v1/missing').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe(404);
    expect((error as ApiError).requestId).toBe('rid-1');
  });

  it('检测类 POST 遇 502 不自动重试', async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ code: 502, message: 'bad_gateway' }, 502));
    vi.stubGlobal('fetch', fetchMock);
    await expect(request('/v1/detect/image', { method: 'POST', body: new FormData() })).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('GET 遇 502 重试一次后成功', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ code: 502, message: 'bad_gateway' }, 502))
      .mockResolvedValueOnce(jsonResponse({ code: 0, message: 'ok', data: { ok: true } }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(request<{ ok: boolean }>('/v1/tasks')).resolves.toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('非 JSON 响应抛 ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('<html>oops</html>', { status: 200 })));
    await expect(request('/v1/x')).rejects.toBeInstanceOf(ApiError);
  });
});