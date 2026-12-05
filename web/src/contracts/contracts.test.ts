// W1 契约测试（v2 I3）：fixture 必须通过生成物 Zod；删字段/改类型会红，新增可选字段允许。
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ReportPayloadSchema } from '../entities/report/schema.gen';
import { TaskRowSchema } from '../entities/task/schema.gen';
import { ObjectionRowSchema } from '../entities/objection/schema.gen';
import { TraceResultSchema } from '../entities/provenance/schema.gen';
import { CapabilitiesPayloadSchema } from '../entities/capability/schema.gen';
import { StatsPayloadSchema } from '../entities/stats/schema.gen';
import { ApiKeyRowSchema } from '../entities/key/schema.gen';
import { AuditRowSchema } from '../entities/audit/schema.gen';

const FIXTURES = join(process.cwd(), 'src', 'contracts', '__fixtures__');
const CASES = [
  ['report', ReportPayloadSchema],
  ['report.full', ReportPayloadSchema],
  ['task', TaskRowSchema],
  ['objection', ObjectionRowSchema],
  ['provenance', TraceResultSchema],
  ['capability', CapabilitiesPayloadSchema],
  ['stats', StatsPayloadSchema],
  ['key', ApiKeyRowSchema],
  ['audit', AuditRowSchema],
] as const;

describe('契约 fixture（schema.parse 必须过）', () => {
  for (const [name, schema] of CASES) {
    it(`${name}.json`, () => {
      const json = JSON.parse(readFileSync(join(FIXTURES, `${name}.json`), 'utf8')) as unknown;
      const parsed = schema.safeParse(json);
      if (!parsed.success) {
        throw new Error(JSON.stringify(parsed.error.issues, null, 2));
      }
      expect(parsed.success).toBe(true);
    });
  }

  it('缺必填字段必红', () => {
    expect(ReportPayloadSchema.safeParse({ report_id: 'x' }).success).toBe(false);
  });
});