import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const reportFixture = JSON.parse(
  readFileSync(join(process.cwd(), 'src', 'contracts', '__fixtures__', 'report.json'), 'utf8'),
) as unknown;

const envelope = (data: unknown) =>
  JSON.stringify({ code: 0, message: 'ok', request_id: 'e2e-a11y', data });

interface AxeViolation {
  id: string;
  impact: string | null;
  help: string;
  nodes: unknown[];
}

async function runAxe(page: Page): Promise<AxeViolation[]> {
  await page.addScriptTag({ path: join(process.cwd(), 'node_modules', 'axe-core', 'axe.min.js') });
  const violations = await page.evaluate(async () => {
    const axe = (window as unknown as { axe: { run: (c: Document, o: unknown) => Promise<{ violations: AxeViolation[] }> } }).axe;
    const results = await axe.run(document, { rules: { 'color-contrast': { enabled: false } } });
    return results.violations;
  });
  return violations;
}

function critical(violations: AxeViolation[]): AxeViolation[] {
  return violations.filter((v) => v.impact === 'critical');
}

test.describe('4 主页面 axe（真实 Chromium；color-contrast 因主题变量在浏览器端仍需人工确认）', () => {
  test('首页', async ({ page }) => {
    await page.goto('/home');
    await expect(page.getByText('开始检测').first()).toBeVisible();
    expect(critical(await runAxe(page))).toEqual([]);
  });

  test('登录页', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByPlaceholder('用户名、邮箱或手机号')).toBeVisible();
    expect(critical(await runAxe(page))).toEqual([]);
  });

  test('异议页', async ({ page }) => {
    await page.route('**/v1/objections**', (route) =>
      route.fulfill({
        contentType: 'application/json',
        body: envelope({
          items: [{
            objection_id: 'obj_a11y',
            report_id: 'rpt_a11y',
            contact_method: 'email',
            contact_info: 'user@example.com',
            reason: 'a11y 样例',
            status: 'pending',
            reply: null,
            created_at: '2026-12-05T02:00:00Z',
            handled_at: null,
          }],
          total: 1,
        }),
      }));
    await page.goto('/objection-handle');
    await expect(page.getByText('rpt_a11y').first()).toBeVisible();
    expect(critical(await runAxe(page))).toEqual([]);
  });

  test('报告页', async ({ page }) => {
    await page.route('**/v1/report/**', (route) =>
      route.fulfill({ contentType: 'application/json', body: envelope(reportFixture) }));
    await page.goto('/report-detail?report_id=rpt_a11y');
    await expect(page.getByText('内容溯源')).toBeVisible();
    expect(critical(await runAxe(page))).toEqual([]);
  });
});