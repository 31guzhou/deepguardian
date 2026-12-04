import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import ObjectionHandlePage from './index';
import { expectNoCriticalA11y } from '../../test/a11y';

const rows = [
  {
    objection_id: 'obj_pending',
    report_id: 'rpt_pending',
    contact_method: 'email',
    contact_info: 'user@example.com',
    reason: '对判定结果有异议',
    status: 'pending',
    reply: null,
    created_at: '2026-12-05T02:00:00Z',
    handled_at: null,
  },
  {
    objection_id: 'obj_done',
    report_id: 'rpt_done',
    contact_method: 'phone',
    contact_info: '13800000000',
    reason: '已完成样例',
    status: 'completed',
    reply: '已复核，维持原结论',
    created_at: '2026-12-04T02:00:00Z',
    handled_at: '2026-12-04T03:00:00Z',
  },
];

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/objection-handle']}>
        <ObjectionHandlePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () =>
    new Response(JSON.stringify({ code: 0, message: 'ok', data: { items: rows, total: rows.length } }), { status: 200 })));
});

afterEach(() => vi.unstubAllGlobals());

describe('异议页（W5 集成 + a11y）', () => {
  it('列表加载 → 选中 → 详情显示；pending 有处置动作', async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText('rpt_pending')).toBeInTheDocument());

    await userEvent.click(screen.getByText('rpt_pending'));
    expect(await screen.findByText('异议理由 · REASON')).toBeInTheDocument();
    expect(screen.getByLabelText('异议处置状态')).toBeInTheDocument();
  });

  it('completed 记录不提供任何处置动作（I7 状态机）', async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText('rpt_done')).toBeInTheDocument());
    await userEvent.click(screen.getByText('rpt_done'));
    expect(await screen.findByText(/该异议已完成，无可用动作/)).toBeInTheDocument();
  });

  it('无 critical 可访问性违规', async () => {
    const { container } = renderPage();
    await waitFor(() => expect(screen.getByText('rpt_pending')).toBeInTheDocument());
    await expectNoCriticalA11y(container);
  });
});