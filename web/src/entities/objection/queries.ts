import { queryOptions } from '@tanstack/react-query';
import { z } from 'zod';
import { request } from '../../shared/api/http';
import { ObjectionRowSchema } from './schema.gen';
import type { ObjectionRow } from './types.gen';

const ObjectionListSchema = z.object({
  items: z.array(ObjectionRowSchema),
  total: z.number(),
});

/** 异议列表（v2 §5.3）：staleTime 0，提交/处置后由 features 失效。 */
export const objectionsQuery = () =>
  queryOptions({
    queryKey: ['objections'],
    queryFn: async (): Promise<ObjectionRow[]> =>
      ObjectionListSchema.parse(await request<unknown>('/v1/objections?limit=200')).items as ObjectionRow[],
    staleTime: 0,
    gcTime: 5 * 60_000,
  });