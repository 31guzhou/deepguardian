/**
 * 能力 → 口径上下文（v2 §8）：ClaimGate 未显式传 context 时，从共享能力查询取条件。
 * 查询失败/未完成时 context 为 null——不能证明条件满足，也不在 dev 里炸页面；
 * 由 ClaimGate 渲染 fallback，等价于"未满足即不展示断言"。
 */
import { useQuery } from '@tanstack/react-query';
import { capabilityQuery } from '../entities/capability/queries';
import { claimContextFromCapabilities, type ClaimContext } from '../entities/capability/model';

export interface ClaimContextState {
  context: ClaimContext | null;
  loading: boolean;
  unavailable: boolean;
}

export function useClaimContext(): ClaimContextState {
  const query = useQuery({ ...capabilityQuery(), retry: 0 });
  if (query.isPending) return { context: null, loading: true, unavailable: false };
  if (query.isError || !query.data) return { context: null, loading: false, unavailable: true };
  return {
    context: claimContextFromCapabilities(query.data),
    loading: false,
    unavailable: false,
  };
}