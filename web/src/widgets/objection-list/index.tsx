import { useState } from 'react';
import { Btn, Pill } from '../../design/ui';
import { FIELD } from '../../shared/ui/field';
import { formatTime } from '../../shared/lib/format';
import { STATUS_TEXT, STATUS_TONE } from '../../entities/objection/view';
import type { ObjectionRow } from '../../entities/objection/types.gen';

const PAGE_SIZE = 10;

interface Props {
  rows: ObjectionRow[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  isLoading: boolean;
  error: string;
}

export default function ObjectionList({ rows, selectedId, onSelect, isLoading, error }: Props) {
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  const filtered = searchTerm
    ? rows.filter((row) => {
      const q = searchTerm.trim().toLowerCase();
      return [row.objection_id, row.report_id, STATUS_TEXT[row.status], row.reason]
        .some((value) => String(value ?? '').toLowerCase().includes(q));
    })
    : rows;

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(currentPage, totalPages);
  const startIndex = (safePage - 1) * PAGE_SIZE;
  const pageRows = filtered.slice(startIndex, startIndex + PAGE_SIZE);
  const rangeStart = filtered.length === 0 ? 0 : startIndex + 1;
  const rangeEnd = Math.min(safePage * PAGE_SIZE, filtered.length);

  const changePage = (page: number) => {
    if (page >= 1 && page <= totalPages) setCurrentPage(page);
  };

  return (
    <section className="dg-card flex min-w-0 flex-col">
      <div className="border-b px-5 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
        <div className="flex items-baseline justify-between gap-3">
          <div>
            <div className="dg-label">异议 / 复核 · OBJECTIONS</div>
            <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>记录列表</h2>
          </div>
          <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
            {filtered.length} 条
          </span>
        </div>

        <div className="mt-3 flex items-center gap-2">
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); setCurrentPage(1); } }}
            placeholder="搜索异议号 / 报告号 / 状态"
            aria-label="搜索异议记录"
            className="h-9 min-w-0 flex-1 bg-transparent px-3 text-[12px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
            style={FIELD}
          />
          <Btn variant="outline-invert" size="sm" onClick={() => setCurrentPage(1)}>查询</Btn>
        </div>
      </div>

      <div className="min-h-[180px] flex-1">
        {isLoading ? (
          <div className="px-5 py-8 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>正在加载异议记录…</div>
        ) : pageRows.length === 0 ? (
          <div className="m-4 border border-dashed px-4 py-8 text-center" style={{ borderColor: 'var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}>
            <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>
              {rows.length === 0 ? '暂无异议记录' : '当前搜索没有命中记录'}
            </p>
            <p className="mt-1.5 text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              {error || (rows.length === 0
                ? '异议经 POST /v1/objection 落库后出现在这里；列表来自 GET /v1/objections（按租户）。'
                : '换一个关键词再试。')}
            </p>
          </div>
        ) : (
          pageRows.map((row) => {
            const active = selectedId === row.objection_id;
            return (
              <button
                key={row.objection_id}
                type="button"
                onClick={() => onSelect(row.objection_id)}
                className="block w-full border-b px-5 py-3 text-left"
                style={{
                  borderColor: 'var(--dg-desk-line)',
                  borderLeft: '2px solid ' + (active ? 'var(--dg-desk-accent)' : 'transparent'),
                  background: active ? 'rgba(216,162,74,0.07)' : 'transparent',
                }}
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="dg-num min-w-0 truncate text-[12px]" title={row.report_id} style={{ color: 'var(--dg-desk-text)' }}>
                    {row.report_id}
                  </span>
                  <Pill tone={STATUS_TONE[row.status]}>{STATUS_TEXT[row.status]}</Pill>
                </div>
                <div className="mt-1 flex items-center justify-between gap-3">
                  <span className="dg-num truncate text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {row.objection_id}
                  </span>
                  <span className="dg-num whitespace-nowrap text-[10.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>
                    {formatTime(row.created_at)}
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t px-5 py-3" style={{ borderColor: 'var(--dg-desk-line)' }}>
        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-desk-text-2)' }}>
          显示 {rangeStart}–{rangeEnd} 条 / 共 {filtered.length} 条
        </span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => changePage(safePage - 1)}
            disabled={safePage <= 1}
            className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
          >
            上一页
          </button>
          {Array.from({ length: totalPages }, (_, index) => index + 1).map((page) => (
            <button
              key={page}
              type="button"
              onClick={() => changePage(page)}
              className="dg-num h-7 min-w-[28px] px-2 text-[11.5px]"
              style={{
                border: '1px solid var(--dg-desk-line)',
                borderRadius: 'var(--dg-r)',
                background: page === safePage ? 'var(--dg-desk-accent)' : 'transparent',
                color: page === safePage ? 'var(--dg-desk)' : 'var(--dg-desk-text-2)',
              }}
            >
              {page}
            </button>
          ))}
          <button
            type="button"
            onClick={() => changePage(safePage + 1)}
            disabled={safePage >= totalPages}
            className="h-7 px-2.5 text-[11.5px] disabled:opacity-40"
            style={{ border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)', color: 'var(--dg-desk-text-2)' }}
          >
            下一页
          </button>
        </div>
      </div>
    </section>
  );
}