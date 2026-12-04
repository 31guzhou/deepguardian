import axe from 'axe-core';

/**
 * W5：可访问性门禁（jsdom 版）。jsdom 无布局与颜色计算，关闭 color-contrast，
 * 只断言结构/标签/角色类 critical 违规为 0。真实浏览器 a11y 仍待 Playwright。
 */
export async function expectNoCriticalA11y(container: HTMLElement = document.body): Promise<void> {
  const results = await axe.run(container, {
    rules: { 'color-contrast': { enabled: false } },
  });
  const critical = results.violations.filter((v) => v.impact === 'critical');
  if (critical.length > 0) {
    throw new Error(
      'critical a11y violations:\n' +
        critical.map((v) => `- ${v.id}: ${v.help}（${v.nodes.length} 个节点）`).join('\n'),
    );
  }
}