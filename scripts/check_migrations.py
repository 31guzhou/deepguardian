"""迁移演进门禁：forward-only + expand/contract 标记 + 版本唯一。

规则见 docs/MIGRATION_POLICY.md：
1. 文件名必须是 V<整数>__<小写 slug>.sql，版本唯一；
2. 破坏性语句（DROP TABLE/COLUMN/VIEW、TRUNCATE、RENAME COLUMN、DELETE FROM）
   只允许出现在带 `-- dg:contract <release>` 头注释的迁移里；
3. 不提供 down/回滚：回滚 = 备份恢复，或新增 V<n+1> 前向修复。

局限（有意为之）：这是逐行正则 lint，不是 SQL 解析器；注释里的词不算，
字符串字面量里的词可能误报。误报时用 `-- dg:contract` 显式声明意图，而不是关掉检查。

用法：python scripts/check_migrations.py；退出码 0 通过 / 1 违规。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List

DG_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = DG_ROOT / "inference" / "store" / "migrations"

NAME_RE = re.compile(r"^V(\d+)__([a-z0-9][a-z0-9_]*)\.sql$")
DESTRUCTIVE_RE = re.compile(
    r"\b(?:DROP\s+(?:TABLE|COLUMN|VIEW)|TRUNCATE\s+TABLE|RENAME\s+COLUMN|DELETE\s+FROM)\b",
    re.IGNORECASE,
)
CONTRACT_RE = re.compile(r"^\s*--\s*dg:contract\s+(\S+)", re.IGNORECASE | re.MULTILINE)


def strip_line_comments(sql: str) -> str:
    """去掉 `--` 行注释，避免注释里的 DROP 被当成语句。"""
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def check_dir(root: Path = MIGRATIONS_DIR) -> List[str]:
    """返回违规描述列表；空列表 = 通过。"""
    issues: List[str] = []
    files = sorted(root.glob("*.sql"))
    if not files:
        return ["%s 下没有 .sql 迁移" % root]

    versions = {}
    for path in files:
        match = NAME_RE.match(path.name)
        if not match:
            issues.append("%s: 文件名应为 V<版本>__<小写 slug>.sql" % path.name)
            continue

        version = int(match.group(1))
        if version in versions:
            issues.append("%s: 版本 V%d 与 %s 重复" % (path.name, version, versions[version]))
        versions[version] = path.name

        sql = path.read_text(encoding="utf-8")
        if CONTRACT_RE.search(sql):
            continue  # 已声明 contract 阶段，允许破坏性语句

        hit = DESTRUCTIVE_RE.search(strip_line_comments(sql))
        if hit:
            issues.append(
                "%s: 破坏性语句 %r 缺少 `-- dg:contract <release>` 头注释"
                % (path.name, hit.group(0))
            )
    return issues


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 迁移 forward-only 门禁")
    parser.add_argument("--dir", default=str(MIGRATIONS_DIR), help="迁移目录")
    args = parser.parse_args(argv)

    issues = check_dir(Path(args.dir))
    if issues:
        for issue in issues:
            print("FAIL: %s" % issue)
        print("结果：FAIL（%d 项违规）；规则见 docs/MIGRATION_POLICY.md" % len(issues))
        return 1
    print("结果：PASS（forward-only，破坏性变更均有 contract 标记）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())