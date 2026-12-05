import type { Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * 页面级接口 stub（无后端跑 a11y/页面冒烟用）。
 * data 一律取自 src/contracts/__fixtures__/：那些 fixture 已被
 * src/contracts/contracts.test.ts 用 schema.gen.ts 的 Zod 校验过，
 * 所以页面拿到的是契约合法数据，不会因校验失败进错误态。
 */
function fixture(name: string): Record<string, unknown> {
  return JSON.parse(
    readFileSync(join(process.cwd(), 'src', 'contracts', '__fixtures__', `${name}.json`), 'utf8'),
  ) as Record<string, unknown>;
}

const envelope = (data: unknown, code = 0, message = 'ok') =>
  JSON.stringify({ code, message, request_id: 'e2e-stub', data });

export async function stubApi(page: Page): Promise<void> {
  const ok = (pattern: string, data: unknown) =>
    page.route(pattern, (route) =>
      route.fulfill({ contentType: 'application/json', body: envelope(data) }));

  const task = fixture('task');
  const objection = fixture('objection');
  const report = fixture('report');

  await ok('**/v1/agent/capabilities**', fixture('capability'));
  await ok('**/v1/tasks**', { items: [task], total: 1 });
  await ok('**/v1/task/**', task);
  await ok('**/v1/stats**', fixture('stats'));
  await ok('**/v1/keys**', { items: [fixture('key')], total: 1 });
  await ok('**/v1/logs**', { items: [fixture('audit')], total: 1 });
  await ok('**/v1/objections**', { items: [objection], total: 1 });
  await ok('**/v1/report/**', report);
  // POST /v1/detect/* 的 data 段与报告内 report 同构（DetectionData），本文件只在交互时才触发。
  await ok('**/v1/detect/**', report.report);
  await page.route('**/v1/consult**', (route) =>
    route.fulfill({ contentType: 'application/json', body: envelope(null, 501, 'not_implemented') }));
  await ok('**/v1/auth/login**', { token: 'e2e-token', token_type: 'Bearer', expires_in: 3600, tenant: { tenant_id: 'tn_e2e' } });
}

/** 需要登录态的页：导航前写入 sessionStorage（dg_token / dg_api_key）。 */
export async function stubSession(page: Page): Promise<void> {
  await page.addInitScript(() => {
    sessionStorage.setItem('dg_token', 'e2e-token');
    sessionStorage.setItem('dg_api_key', 'dgk_e2e_00000000000000000000000000000000');
  });
}