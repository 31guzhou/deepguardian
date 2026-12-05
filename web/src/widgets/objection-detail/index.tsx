import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Btn, Pill } from '../../design/ui';
import { FIELD, OPTION } from '../../shared/ui/field';
import { formatTime } from '../../shared/lib/format';
import { STATUS_TEXT, STATUS_TONE } from '../../entities/objection/view';
import { allowedActions, toObjectionStatus } from '../../entities/objection/model';
import type { ObjectionRow } from '../../entities/objection/types.gen';

interface Props {
  row: ObjectionRow;
  onHandle: (status: 'processing' | 'completed', reply: string) => void;
  isHandling: boolean;
  error: string;
}

export default function ObjectionDetail({ row, onHandle, isHandling, error }: Props) {
  const status = toObjectionStatus(row);
  // I7：可执行动作只由服务端状态推导，页面/组件不自行判断。
  const actions = status ? allowedActions(status) : [];
  const canProcess = actions.includes('startProcessing');
  const canComplete = actions.includes('complete');
  const [action, setAction] = useState<'processing' | 'completed'>(canProcess ? 'processing' : 'completed');
  const [reply, setReply] = useState('');
  const [localError, setLocalError] = useState('');

  const submit = () => {
    if (!canComplete && action === 'completed') return;
    if (action === 'completed' && !reply.trim()) {
      setLocalError('标记完成需要填写处理回复。');
      return;
    }
    setLocalError('');
    onHandle(action, reply);
  };

  return (
    <section className="dg-card">
      <div className="flex items-start justify-between gap-3 border-b px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
        <div>
          <div className="dg-label">详情 · DETAIL</div>
          <h2 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>{row.report_id}</h2>
        </div>
        <Pill tone={STATUS_TONE[row.status]}>{STATUS_TEXT[row.status]}</Pill>
      </div>

      <div>
        <dl>
          {([
            ['异议号', row.objection_id, true],
            ['提交时间', formatTime(row.created_at), true],
            ['联系方式', row.contact_method, false],
            ['联系信息', row.contact_info, false],
          ] as Array<[string, string, boolean]>).map(([label, value, mono]) => (
            <div
              key={String(label)}
              className="grid grid-cols-[92px_minmax(0,1fr)] items-baseline gap-4 border-b px-6 py-2.5"
              style={{ borderColor: 'var(--dg-desk-line)' }}
            >
              <dt className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>{label}</dt>
              <dd className={(mono ? 'dg-num ' : '') + 'min-w-0 truncate text-[12px]'} title={String(value)} style={{ color: 'var(--dg-desk-text)' }}>
                {value}
              </dd>
            </div>
          ))}
          <div className="grid grid-cols-[92px_minmax(0,1fr)] items-baseline gap-4 border-b px-6 py-2.5" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <dt className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>关联报告</dt>
            <dd className="min-w-0 truncate text-[12px]">
              <Link
                to={'/report-detail?report_id=' + row.report_id}
                className="dg-num underline decoration-1 underline-offset-2"
                style={{ color: 'var(--dg-desk-text)' }}
              >
                {row.report_id}
              </Link>
            </dd>
          </div>
          <div className="grid grid-cols-[92px_minmax(0,1fr)] items-baseline gap-4 border-b px-6 py-2.5" style={{ borderColor: 'var(--dg-desk-line)' }}>
            <dt className="text-[11.5px]" style={{ color: 'var(--dg-desk-text-2)' }}>处理时间</dt>
            <dd className="dg-num text-[12px]" style={{ color: 'var(--dg-desk-text)' }}>{formatTime(row.handled_at)}</dd>
          </div>
        </dl>

        <div className="border-b px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
          <div className="dg-label">异议理由 · REASON</div>
          <p className="mt-2 whitespace-pre-wrap text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text)' }}>
            {row.reason}
          </p>
        </div>

        <div className="px-6 py-4">
          <div className="dg-label">处理回复 · REPLY</div>
          {row.reply ? (
            <p className="mt-2 whitespace-pre-wrap text-[12.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              {row.reply}
            </p>
          ) : (
            <p className="mt-2 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              尚无回复。完成处置时必须给出回复（POST /v1/objection/&lt;id&gt;，admin 角色）。
            </p>
          )}
        </div>

        <div className="border-t px-6 py-4" style={{ borderColor: 'var(--dg-desk-line)' }}>
          <div className="dg-label">处置 · HANDLE（admin）</div>
          {actions.length === 0 ? (
            <p className="mt-2 text-[12px]" style={{ color: 'var(--dg-desk-text-2)' }}>
              该异议已完成，无可用动作（状态机：pending → processing → completed）。
            </p>
          ) : (
            <>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <select
                  value={action}
                  onChange={(e) => setAction(e.target.value as 'processing' | 'completed')}
                  aria-label="异议处置状态"
                  className="h-9 px-2 text-[12px] outline-none"
                  style={FIELD}
                >
                  {canProcess ? <option value="processing" style={OPTION}>转处理中</option> : null}
                  {canComplete ? <option value="completed" style={OPTION}>标记完成（需回复）</option> : null}
                </select>
                <input
                  type="text"
                  value={reply}
                  onChange={(e) => setReply(e.target.value)}
                  placeholder="处理结论 / 回复（完成时必填）"
                  aria-label="处理回复"
                  className="h-9 min-w-0 flex-1 bg-transparent px-3 text-[12px] outline-none placeholder:text-[color:var(--dg-desk-text-2)]"
                  style={FIELD}
                />
                <Btn variant="outline-invert" size="sm" onClick={submit} disabled={isHandling} className="disabled:opacity-60">
                  {isHandling ? '提交中…' : '提交处理'}
                </Btn>
              </div>
              {localError || error ? (
                <p className="mt-2 text-[12px] leading-relaxed" style={{ color: 'var(--dg-forged)' }}>{localError || error}</p>
              ) : null}
            </>
          )}
        </div>
      </div>
    </section>
  );
}