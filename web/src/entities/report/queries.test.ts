import { describe, it, expect, vi, afterEach } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { reportQuery } from './queries';

const fixture = JSON.parse(
  readFileSync(join(process.cwd(), 'src', 'contracts', '__fixtures__', 'report.json'), 'utf8'),
) as unknown;

const envelope = (data: unknown) =>
  new Response(JSON.stringify({ code: 0, message: 'ok', data }), { status: 200 });

afterEach(() => vi.unstubAllGlobals());

describe('reportQuery（I2/I3）', () => {
  it('queryFn 解包成功并返回契约数据', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => envelope(fixture)));
    const data = await reportQuery('rpt_1').queryFn!({} as never);
    expect((data as { report_id: string }).report_id).toBe('rpt_20261205_demo0001');
  });

  it('响应不符合契约时在边界抛错，不污染缓存', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => envelope({ report_id: 'only-id' })));
    await expect(reportQuery('rpt_1').queryFn!({} as never)).rejects.toBeTruthy();
  });
});