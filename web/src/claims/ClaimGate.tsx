/**
 * 口径门控（v2 I4）：<ClaimGate claim="cross-modal">...</ClaimGate>
 * dev/test 条件不满足即抛错（逼改文案）；prod 静默不渲染并回调 onBlocked 上报。
 */
import { useEffect, type ReactNode } from 'react';
import { CLAIMS, type ClaimId } from './registry';
import { claimVisibility, type ClaimContext, type ClaimVisibility } from '../entities/capability/model';

export function visibilityFor(claimId: ClaimId, context: ClaimContext): ClaimVisibility {
  return claimVisibility(CLAIMS[claimId], context, import.meta.env.DEV);
}

interface Props {
  claim: ClaimId;
  context: ClaimContext;
  children: ReactNode;
  onBlocked?: (claim: ClaimId) => void;
}

export function ClaimGate({ claim, context, children, onBlocked }: Props) {
  const visibility = visibilityFor(claim, context);

  useEffect(() => {
    if (visibility === 'hidden') onBlocked?.(claim);
  }, [visibility, claim, onBlocked]);

  if (visibility === 'throw') {
    const missing = CLAIMS[claim].requires.join(', ');
    throw new Error(`ClaimGate: claim "${claim}" 的条件未满足（requires: ${missing}）；改文案或去掉断言。`);
  }
  if (visibility === 'hidden') return null;
  return <>{children}</>;
}