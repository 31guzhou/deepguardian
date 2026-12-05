import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';

const KEY = 'dgk_dev_00000000000000000000000000000000';
const SAMPLE = 'D:\\all\\2-DG\\ImageTampering\\ImageTampering\\data_example\\Tp_D_CRN_M_N_pla00035_pla00033_10997.jpg';

/**
 * 真实网关联调。默认跳过，只有本机起了 Flask :8081 + 网关 :8080 时用：
 *   $env:DG_REAL_GATEWAY='1'; npm run e2e -- e2e/real-backend.spec.ts
 */
test.describe('真实网关（DG_REAL_GATEWAY=1）', () => {
  test.skip(process.env.DG_REAL_GATEWAY !== '1', '需要本机 8080/8081 与真实图像样本');
  test.setTimeout(120_000);

  test('能力接口 + 真实图像检测 + 报告页真实渲染', async ({ page, request }) => {
    const headers = { 'X-Api-Key': KEY };

    const cap = await request.get('/v1/agent/capabilities', { headers });
    expect(cap.ok()).toBeTruthy();
    const capBody = await cap.json();
    expect(capBody.code).toBe(0);
    expect(capBody.data.content_types.image.status).toBe('implemented');
    expect(capBody.data.cross_modal.mode).toBe('report_only');

    const detection = await request.post('/v1/detect/image', {
      headers,
      multipart: {
        file: { name: 'sample.jpg', mimeType: 'image/jpeg', buffer: readFileSync(SAMPLE) },
        scene: 'free',
      },
      timeout: 90_000,
    });
    expect(detection.ok()).toBeTruthy();
    const detected = await detection.json();
    expect(detected.code).toBe(0);
    expect(detected.data.report_id).toBeTruthy();
    expect(detected.data.result).toMatch(/real|fake|suspicious|undetermined/);

    await page.addInitScript((key) => {
      sessionStorage.setItem('dg_api_key', key);
    }, KEY);

    await page.goto(`/report-detail?report_id=${detected.data.report_id}`);
    await expect(page.getByText('内容溯源')).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText('鉴定报告 / REPORT')).toBeVisible();
  });
});