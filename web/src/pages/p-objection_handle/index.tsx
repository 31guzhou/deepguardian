import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { DeskShell } from '../../components/AppShell';
import { Btn } from '../../design/ui';
import { ApiError } from '../../shared/api/http';
import { objectionsQuery, useHandleObjection, useSubmitObjection } from '../../entities/objection/queries';
import ObjectionList from '../../widgets/objection-list';
import ObjectionDetail from '../../widgets/objection-detail';
import ObjectionForm from '../../widgets/objection-form';

const errText = (error: unknown, prefix: string): string =>
  error instanceof ApiError ? `${prefix}：${error.message}（${error.code}）` : `${prefix}：网络错误`;

export default function ObjectionHandlePage() {
  const [searchParams] = useSearchParams();
  const reviewMode = searchParams.get('type') === 'expert_review';
  const reportIdParam = searchParams.get('report_id') ?? '';
  const reasonParam = searchParams.get('reason') ?? '';

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showSuccess, setShowSuccess] = useState(false);
  const [submittedId, setSubmittedId] = useState('');

  const list = useQuery(objectionsQuery());
  const submitMutation = useSubmitObjection();
  const handleMutation = useHandleObjection();

  const rows = list.data ?? [];
  const selected = rows.find((row) => row.objection_id === selectedId) ?? null;
  const listError = list.error ? errText(list.error, '加载失败') : '';
  const submitError = submitMutation.error ? errText(submitMutation.error, '提交失败') : '';
  const handleError = handleMutation.error ? errText(handleMutation.error, '处理失败') : '';

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '异议处理 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  return (
    <DeskShell
      title="异议处理"
      meta="异议受理 · 处置回复 · 落库列表　｜　GET /v1/objections · POST /v1/objection · POST /v1/objection/:id"
      actions={<Btn to="/user-center" variant="outline-invert" size="sm">检测记录</Btn>}
    >
      <div className="grid gap-6 xl:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
        <ObjectionList
          rows={rows}
          selectedId={selectedId}
          onSelect={setSelectedId}
          isLoading={list.isLoading}
          error={listError}
        />

        <div className="min-w-0">
          {selected ? (
            <ObjectionDetail
              key={selected.objection_id + selected.status}
              row={selected}
              onHandle={(status, reply) => handleMutation.mutate({ id: selected.objection_id, status, reply })}
              isHandling={handleMutation.isPending}
              error={handleError}
            />
          ) : (
            <section className="dg-card">
              <div className="px-6 py-10 text-center">
                <p className="text-[13px]" style={{ color: 'var(--dg-desk-text)' }}>从左侧选择一条异议记录查看详情</p>
                <p className="mx-auto mt-1.5 max-w-[440px] text-[11.5px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
                  列表来自 GET /v1/objections；处置结果由 admin 通过 POST /v1/objection/:id 写入，完成时需给出回复。
                </p>
              </div>
            </section>
          )}

          <ObjectionForm
            reportIdParam={reportIdParam}
            reasonParam={reasonParam}
            reviewMode={reviewMode}
            onSubmit={(values) => {
              submitMutation.mutate(values, {
                onSuccess: (row) => {
                  setSubmittedId(row.objection_id);
                  setSelectedId(row.objection_id);
                  setShowSuccess(true);
                },
              });
            }}
            isSubmitting={submitMutation.isPending}
            error={submitError}
          />

          <p className="mt-4 text-[11px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
            异议记录落库并可跨会话查看；状态流转 pending → processing → completed，completed 必须带回复。处置接口需要 admin 角色，其余角色调用返回 403。
          </p>
        </div>
      </div>

      {showSuccess ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(6,10,14,0.72)' }}>
          <div className="w-full max-w-sm p-6" style={{ background: 'var(--dg-desk-2)', border: '1px solid var(--dg-desk-line)', borderRadius: 'var(--dg-r)' }}>
            <div className="dg-label">受理 · ACCEPTED</div>
            <h3 className="mt-1 text-[15px] font-semibold" style={{ color: 'var(--dg-desk-text)' }}>异议已登记</h3>
            <p className="mt-2 text-[12px] leading-relaxed" style={{ color: 'var(--dg-desk-text-2)' }}>
              网关已返回 objection_id，状态 status=pending；处置由 admin 在详情区提交，完成后状态与回复会同步到列表。
            </p>
            <p className="dg-num mt-3 truncate text-[11px]" style={{ color: 'var(--dg-desk-text)' }}>{submittedId}</p>
            <div className="mt-5 flex justify-end">
              <Btn variant="invert" size="sm" onClick={() => setShowSuccess(false)}>确定</Btn>
            </div>
          </div>
        </div>
      ) : null}
    </DeskShell>
  );
}