import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const reportFixture = JSON.parse(
  readFileSync(join(process.cwd(), 'src', 'contracts', '__fixtures__', 'report.json'), 'utf8'),
) as unknown;

const envelope = (data: unknown) =>
  JSON.stringify({ code: 0, message: 'ok', request_id: 'e2e-visual', data });

const objections = [{
  objection_id: 'obj_visual_1',
  report_id: 'rpt_visual_1',
  contact_method: 'email',
  contact_info: 'user@example.com',
  reason: '视觉回归样例',
  status: 'pending',
  reply: null,
  created_at: '2026-12-05T02:00:00Z',
  handled_at: null,
}];

async function stub(page: Page) {
  await page.route('**/v1/objections**', (route) =>
    route.fulfill({ contentType: 'application/json', body: envelope({ items: objections, total: 1 }) }));
  await page.route('**/v1/report/**', (route) =>
    route.fulfill({ contentType: 'application/json', body: envelope(reportFixture) }));
  await page.route('**/v1/tasks**', (route) =>
    route.fulfill({ contentType: 'application/json', body: envelope({ items: [], total: 0 }) }));
  await page.route('**/v1/stats**', (route) =>
    route.fulfill({ contentType: 'application/json', body: envelope({ range_days: 30, total: 0, success: 0, failed: 0, success_rate: 0, avg_latency_ms: 0, series: [] }) }));
  await page.route('**/v1/keys**', (route) =>
    route.fulfill({ contentType: 'application/json', body: envelope({ items: [], total: 0 }) }));
}

/** 像素级回归：只覆盖两张稳定数据页；数据用固定 fixture，动画关闭。 */
test.describe('视觉回归（像素快照，实验室）', () => {
  test.skip(process.env.DG_VISUAL === '0', 'Linux/CI 无 win32 基线；设置 DG_VISUAL=0 跳过');
  test('首页', async ({ page }) => {
    await page.goto('/home');
    await expect(page.getByText('开始检测').first()).toBeVisible();
    await expect(page).toHaveScreenshot('home.png', { animations: 'disabled', maxDiffPixelRatio: 0.02 });
  });

  test('API 文档', async ({ page }) => {
    await page.goto('/api-doc');
    await expect(page.getByText('API 文档').first()).toBeVisible();
    await expect(page).toHaveScreenshot('api-doc.png', { animations: 'disabled', maxDiffPixelRatio: 0.02 });
  });

  test('司法检测', async ({ page }) => {
    await stub(page);
    await page.goto('/judicial-detect');
    await expect(page.getByText('司法检测').first()).toBeVisible();
    await page.waitForLoadState('networkidle');
    await expect(page).toHaveScreenshot('judicial-detect.png', { animations: 'disabled', maxDiffPixelRatio: 0.02 });
  });

  test('用户中心', async ({ page }) => {
    await stub(page);
    await page.goto('/user-center');
    await expect(page.getByText('个人中心').first()).toBeVisible();
    await page.waitForLoadState('networkidle');
    await expect(page).toHaveScreenshot('user-center.png', { animations: 'disabled', maxDiffPixelRatio: 0.02 });
  });

  test('登录页', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByPlaceholder('用户名、邮箱或手机号')).toBeVisible();
    await expect(page).toHaveScreenshot('login.png', { animations: 'disabled', maxDiffPixelRatio: 0.02 });
  });

  test('定价页', async ({ page }) => {
    await page.goto('/pricing');
    await expect(page.getByText('定价 - DeepGuardian').first()).toBeVisible().catch(() => {});
    await expect(page.getByText('私有化部署').first()).toBeVisible();
    await expect(page).toHaveScreenshot('pricing.png', { animations: 'disabled', maxDiffPixelRatio: 0.02 });
  });

  test('报告页', async ({ page }) => {
    await stub(page);
    await page.goto('/report-detail?report_id=rpt_visual');
    await expect(page.getByText('内容溯源')).toBeVisible();
    await page.waitForLoadState('networkidle');
    await expect(page).toHaveScreenshot('report-detail.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.02,
    });
  });

  test('异议页', async ({ page }) => {
    await stub(page);
    await page.goto('/objection-handle');
    await expect(page.getByText('obj_visual_1').first()).toBeVisible();
    await page.waitForLoadState('networkidle');
    await expect(page).toHaveScreenshot('objection-handle.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.02,
    });
  });
});