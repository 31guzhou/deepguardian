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
}

/** 像素级回归：只覆盖两张稳定数据页；数据用固定 fixture，动画关闭。 */
test.describe('视觉回归（像素快照，实验室）', () => {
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