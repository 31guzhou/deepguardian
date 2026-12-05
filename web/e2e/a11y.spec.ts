import { test, expect, type Page, type Locator } from '@playwright/test';
import { join } from 'node:path';
import { stubApi, stubSession } from './api-stubs';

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

interface PageCase {
  path: string;
  label: string;
  /** 该页独有文案：证明目标页真的渲染了，而不是被重定向/空过。 */
  marker: (page: Page) => Locator;
  /** /user-center、/api-manage 需要登录态（sessionStorage dg_token / dg_api_key）。 */
  auth?: boolean;
}

const heading = (page: Page, name: string): Locator => page.getByRole('heading', { name, exact: true });
const text = (page: Page, value: string): Locator => page.getByText(value).first();

const PAGES: PageCase[] = [
  { path: '/home', label: '首页', marker: (p) => text(p, '有没有被改过') },
  { path: '/solution', label: '解决方案', marker: (p) => text(p, '选一个场景，看它落在谁的桌面上') },
  { path: '/tech-adv', label: '技术优势', marker: (p) => text(p, '证据先行：两路取证、三源融合、四段裁决') },
  { path: '/pricing', label: '定价', marker: (p) => text(p, '私有化部署') },
  { path: '/free-detect', label: '免费检测', marker: (p) => text(p, '上传一份材料，看它有没有被改过') },
  { path: '/smart-consult', label: '智能咨询', marker: (p) => text(p, '先问清楚') },
  { path: '/api-doc', label: 'API 文档', marker: (p) => text(p, '统一包裹 + 十五个错误码') },
  { path: '/enterprise-consult', label: '企业咨询', marker: (p) => text(p, '一张表单，五个字段决定方案') },
  { path: '/about-us', label: '关于我们', marker: (p) => text(p, '不能证明的不写') },
  { path: '/login', label: '登录', marker: (p) => p.getByPlaceholder('用户名、邮箱或手机号') },
  { path: '/register', label: '注册', marker: (p) => p.getByPlaceholder('中文、字母、数字或下划线') },
  { path: '/forgot-password', label: '找回密码', marker: (p) => heading(p, '重置口令') },
  { path: '/user-center', label: '个人中心', marker: (p) => heading(p, '个人中心'), auth: true },
  { path: '/api-manage', label: 'API 管理', marker: (p) => heading(p, 'API 管理'), auth: true },
  { path: '/judicial-detect', label: '司法检测', marker: (p) => heading(p, '司法检测') },
  { path: '/report-detail?report_id=rpt_e2e_a11y', label: '报告详情', marker: (p) => text(p, '内容溯源') },
  { path: '/objection-handle', label: '异议处理', marker: (p) => heading(p, '异议处理') },
];

test.describe('17 路由 axe（真实浏览器；只看 critical，color-contrast 因主题变量仍需人工确认）', () => {
  for (const pageCase of PAGES) {
    test(`${pageCase.label} ${pageCase.path}`, async ({ page }) => {
      await stubApi(page);
      if (pageCase.auth) await stubSession(page);
      await page.goto(pageCase.path);
      await expect(pageCase.marker(page)).toBeVisible();
      expect(critical(await runAxe(page))).toEqual([]);
    });
  }
});