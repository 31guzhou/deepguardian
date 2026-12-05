import type { ApiKeyRow } from './types.gen';

/** POST /v1/keys 一次性返回：行字段 + 明文 api_key（仅创建时出现一次）。 */
export type ApiKeyCreated = ApiKeyRow & {
  api_key: string;
  notice?: string;
};