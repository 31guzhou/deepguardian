# 前端设计规范（DeepGuardian）

> 2026-11-30 起，前端唯一源为 DG/web/src；app 仓库只作构建工作区（web/scripts/build_web.ps1）。
> 本文件是重设计的方向、令牌、组件与验收口径；改版时先看这里，别各页自创。

## 1. 方向

| 表面 | 用在哪 | 语言 |
|---|---|---|
| **A 鉴真档案（浅色·纸面）** | 营销页、免费检测、报告、司法 | 冷纸白底 + 墨色正文 + 1px 细线 + 2px 圆角；宋体只用于报告标题/结论句 |
| **B 取证台（深色·仪器）** | 专业检测、司法工作台、API 管理、答辩大屏 | 近黑蓝底 + 琥珀单一强调色；证据图/热力图在深底上读得清 |

产品名统一为 **DeepGuardian（数字材料鉴伪引擎）**，不在界面上使用“一鉴真章/明鉴秋毫”等替代名。

## 2. 三条硬规则（去模板味的关键）

1. **线与字承担结构，颜色只承担判词**：阴影一律 0；层级用 1px 线、底色深浅、字号字重表达。
2. **判词色只在结论出现**：伪造 = 朱砂 #B23A2E；建议复核 = 琥珀 #A9761E；未发现 = 松绿 #1F6F5C。装饰、图标、按钮一律不用这三色。
3. **圆角只有 2px / 4px**；全站禁渐变（首屏、按钮、卡片都不加渐变底）。

## 3. 令牌（src/design/tokens.css）

- 纸面：--dg-paper #F7F8F9 / --dg-surface #FFFFFF / --dg-surface-2 #F1F3F5
- 墨色：--dg-ink #11161C / --dg-ink-2 #3B444E / --dg-ink-3 #6C7681
- 线：--dg-line #E3E6EA / --dg-line-2 #CFD5DC
- 判词：见上；对应 -soft 底色用于横幅
- 取证台：--dg-desk #0C1116 / --dg-desk-2 #121A22 / --dg-desk-line #22303C / --dg-desk-accent #C8963E
- 字体：--dg-font-ui（思源黑体→系统回退）/ --dg-font-serif（思源宋体，报告用）/ --dg-font-mono（哈希·编号·耗时）
- 字号：12 / 13 / 14 / 16 / 18 / 22 / 28 / 44；正文行高 1.6–1.7；大标题 letter-spacing:-0.02em
- 数字一律 tabular-nums

## 4. 组件（src/design/ui.tsx + src/components/AppShell.tsx）

| 组件 | 用途 | 约束 |
|---|---|---|
| PublicShell | 站点外壳：顶栏 + 页脚 | 顶栏 56px；导航 7 项；右「登录 + 免费检测」 |
| DeskShell | 取证台外壳：深色顶栏 + 232px 左栏 | 左栏 5 项（司法/报告/记录/API/异议） |
| Btn | 主=墨色实心，次=线框 | 高 40 / 32；禁渐变、禁阴影 |
| Pill | 判词/状态药丸 | 仅 forged / suspect / clear / muted 四色 |
| Section / SectionHead | 版面带 + 标题组 | 每节 border-top 1px；标题区最多 2 行 |
| Metric | 数字 + 口径注 | **必须带口径注**（平台级/平台自测/论文协议） |
| ScoreBar | 通道分数与 τ 位 | 条为墨色，τ 竖线朱砂；右对齐 3 位小数 |
| SpineRow | 证据链脊柱 S/R/A/D | 只用于真实序列，不做装饰编号 |
| Figure | 图形卡 + 图注 + 口径 | 图注写“示意图/真实接口返回” |
| Honesty | 诚实声明条 | 页脚/评测/边界区必须出现 |

## 5. 反模式（提交前自查）

- 渐变背景、彩色阴影、translateY(-4px) 类 hover 位移
- 所有卡片同一圆角同一阴影（SaaS 卡堆）
- 每节标题上方都加装饰性小标签；装饰性 01/02/03 编号（真序列除外：S→R→A→D 可用）
- 蓝色系主色 + 紫/青作为第二主色（旧版遗留）
- 编造演示数据（web/scripts/verify_no_fake.mjs 9 项必须全 0）

## 6. 页面映射（迁移进度）

| 页面 | 外壳 | 状态 |
|---|---|---|
| p-home | PublicShell | ✅ 已重设计（2026-11-30） |
| p-tech_adv | PublicShell | ✅ 已重设计（2026-11-30） |
| p-free_detect | PublicShell | ✅ 已重做（含上传区/结果区/历史表配色统一） |
| p-judicial_detect | DeskShell | ✅ 已重做 |
| p-report_detail | PublicShell（打印友好） | ✅ 已重做（含证据查看器、B10 回退读取） |
| p-api_doc | PublicShell | ✅ 已重做（三栏文档） |
| p-api_manage | DeskShell | ✅ 已重做（接 listKeys/getStats/logs） |
| p-user_center | DeskShell | ✅ 已重做 |
| p-objection_handle | DeskShell | ✅ 已重做 |
| p-login / p-register / p-forgot_password | 左右分栏 | ✅ 已重做 |
| p-solution / p-pricing / p-enterprise_consult / p-about_us / p-smart_consult | PublicShell | ✅ 已重做（营销数字带口径） |

## 7. 验收（每次构建）

1. tsc -b 退出 0、vite build 退出 0（web/scripts/build_web.ps1 一次跑完）
2. node web/scripts/verify_no_fake.mjs → 9/9 全 0
3. node web/scripts/verify_dist.mjs web/dist → PASS
4. 1600 / 1920 两档截图无横滚；控制台 0 error
5. 报告页打印预览（@media print）页眉含报告号、页脚含页码

## 8. 未完成（如实记录）

- ✅ **思源子集已接入**：src/assets/fonts/dgsans.woff2（308KB）+ dgserif.woff2（401KB），按源码用字 1076 字 + 基础符号裁剪，@font-face 注册为 DG Sans / DG Serif，离线可用
- ✅ **B6 CRAF 证据图谱已接报告页**：新增 components/EvidenceGraph.tsx（SVG 分层布局 + 点节点看字段/入边），数据来自 report.craf.evidence_graph；空态有说明
- **大屏演示模式**、视觉回归基线脚本未做；A4 打印版式已有 @media print 基础规则（页眉/页脚待补）
- 17 页已全部迁入新设计语言（2026-11-30 收口）；个别页内部仍有少量旧间距待逐像素调
