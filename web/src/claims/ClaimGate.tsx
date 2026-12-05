/**
 * 口径门控（v2 I4）：<ClaimGate claim="cross-modal">...</ClaimGate>
 * - 显式传 context（测试/纯展示）：dev 条件不满足即抛错，prod 隐藏。
 * - 不传 context（页面）：自动读 /v1/agent/capabilities；查询未完成时不渲染，
 *   查询失败时渲染 fallback（无法证明条件即不展示断言，且不炸页面）。
 * - 给了 fallback 的调用点，dev 也不再抛错：fallback 就是"改文案或去掉断言"的实现。
 */
import { useEffect, type ReactNode } from 'react';
import { CLAIMS, type ClaimId } from './registry';
import { claimVisibility, type ClaimContext, type ClaimVisibility } from '../entities/capability/model';
import { useClaimContext } from './useClaimContext';
import { reportClaimBlocked } from './reportBlocked';

export function visibilityFor(claimId: ClaimId, context: ClaimContext): ClaimVisibility {
  return claimVisibility(CLAIMS[claimId], context, import.meta.env.DEV);
}

interface CommonProps {
  claim: ClaimId;
  children: ReactNode;
  fallback?: ReactNode;
  onBlocked?: (claim: ClaimId) => void;
}

interface PureProps extends CommonProps {
  context: ClaimContext;
}

interface ConnectedProps extends CommonProps {
  context?: undefined;
}

export function ClaimGate(props: PureProps | ConnectedProps) {
  // 两个分支各自是独立组件，hooks 不会因 context 出现/消失而改变调用顺序。
  return props.context ? <PureGate {...props} context={props.context} /> : <ConnectedGate {...props} />;
}

function PureGate({ claim, context, children, fallback, onBlocked }: PureProps) {
  const visibility = visibilityFor(claim, context);

  useEffect(() => {
    if (visibility !== 'visible') {
      onBlocked?.(claim);
      reportClaimBlocked(claim);
    }
  }, [visibility, claim, onBlocked]);

  if (visibility === 'throw') {
    if (fallback !== undefined) return <>{fallback}</>;
    const missing = CLAIMS[claim].requires.join(', ');
    throw new Error(`ClaimGate: claim "${claim}" 的条件未满足（requires: ${missing}）；改文案或去掉断言。`);
  }
  if (visibility === 'hidden') return <>{fallback ?? null}</>;
  return <>{children}</>;
}

function ConnectedGate({ claim, children, fallback, onBlocked }: ConnectedProps) {
  const { context, loading, unavailable } = useClaimContext();

  useEffect(() => {
    if (!loading && (unavailable || !context)) {
      onBlocked?.(claim);
      reportClaimBlocked(claim);
    }
  }, [loading, unavailable, context, claim, onBlocked]);

  if (loading) return null;
  if (!context) return <>{fallback ?? null}</>;
  return (
    <PureGate claim={claim} context={context} fallback={fallback} onBlocked={onBlocked}>
      {children}
    </PureGate>
  );
}