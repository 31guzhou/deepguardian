import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const reportFixture = JSON.parse(
  readFileSync(join(process.cwd(), 'src', 'contracts', '__fixtures__', 'report.json'), 'utf8'),
) as { report_id: string; task_id: string; report_sha256: string };

const objections = [
  {
    objection_id: 'obj_e2e_pending',
    report_id: 'rpt_e2e_pending',
    contact_method: 'email',
    contact_info: 'user@example.com',
    reason: 'E2E 待处理样例',
    status: 'pending',
    reply: null,
    created_at: '2026-12-05T02:00:00Z',
    handled_at: null,
  },
  {
    objection_id: 'obj_e2e_done',
    report_id: 'rpt_e2e_done',
    contact_method: 'phone',
    contact_info: '13800000000',
    reason: 'E2E 已完成样例',
    status: 'completed',
    reply: '已复核，维持原结论',
    created_at: '2026-12-04T02:00:00Z',
    handled_at: '2026-12-04T03:00:00Z',
  },
];

const envelope = (data: unknown) =>
  JSON.stringify({ code: 0, message: 'ok', request_id: 'e2e', data });

test.describe('DG 前端 5 条关键流（Playwright，后端用路由 stub）', () => {
  test('1. 首页公开渲染', async ({ page }) => {
    await page.goto('/home');
    await expect(page.getByText('开始检测').first()).toBeVisible();
    await expect(page.getByText(/上传后返回判定/).first()).toBeVisible();
  });

  test('2. 登录页校验与口令显示切换', async ({ page }) => {
    await page.goto('/login');
    await page.getByPlaceholder('用户名、邮箱或手机号').fill('tester');
    await page.getByPlaceholder('请输入密码').fill('123');
    await page.getByPlaceholder('请输入密码').blur();
    await expect(page.getByText('密码长度至少6位')).toBeVisible();

    const password = page.getByPlaceholder('请输入密码');
    await expect(password).toHaveAttribute('type', 'password');
    await page.getByRole('button', { name: '显示' }).click();
    await expect(password).toHaveAttribute('type', 'text');
  });

  test('3. 异议列表 → 详情 → completed 无处置动作（I7）', async ({ page }) => {
    await page.route('**/v1/objections**', (route) =>
      route.fulfill({ contentType: 'application/json', body: envelope({ items: objections, total: 2 }) }));
    await page.goto('/objection-handle');
    await page.getByRole('button', { name: /rpt_e2e_pending/ }).click();
    await expect(page.getByText('异议理由 · REASON')).toBeVisible();
    await expect(page.getByLabel('异议处置状态')).toBeVisible();

    await page.getByRole('button', { name: /rpt_e2e_done/ }).click();
    await expect(page.getByText(/该异议已完成，无可用动作/)).toBeVisible();
  });

  test('4. 异议提交 → 受理对话框', async ({ page }) => {
    await page.route('**/v1/objections**', (route) =>
      route.fulfill({ contentType: 'application/json', body: envelope({ items: [], total: 0 }) }));
    await page.route('**/v1/objection', async (route) => {
      const body = route.request().postDataJSON() as Record<string, string>;
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: envelope({
          objection_id: 'obj_e2e_new',
          report_id: body.report_id,
          contact_method: body.contact_method,
          contact_info: body.contact_info,
          reason: body.reason,
          status: 'pending',
          reply: null,
          created_at: '2026-12-05T04:00:00Z',
          handled_at: null,
        }),
      });
    });

    await page.goto('/objection-handle');
    await page.getByLabel('报告 ID').fill('rpt_e2e_new');
    await page.getByLabel('联系方式').selectOption('email');
    await page.getByLabel('联系信息').fill('user@example.com');
    await page.getByLabel('异议理由').fill('E2E 提交样例');
    await page.getByRole('button', { name: '提交异议' }).click();
    await expect(page.getByText('异议已登记')).toBeVisible();
    await expect(page.getByText('obj_e2e_new')).toBeVisible();
  });

  test('5. 报告页：结论单一出口 + 内容溯源', async ({ page }) => {
    await page.route('**/v1/report/**', (route) =>
      route.fulfill({ contentType: 'application/json', body: envelope(reportFixture) }));
    await page.goto('/report-detail?report_id=rpt_e2e');
    await expect(page.getByText('需人工复核')).toBeVisible();
    await expect(page.getByText('内容溯源')).toBeVisible();
    await expect(page.getByText(/判据未标定/).first()).toBeVisible();
  });
});