# 测试方案：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与门禁本身保障。

## 测试范围与策略

纯文档内容批次，无代码改动——测试主体是**内容门禁链**（机械校验，全部已有工具化）：

1. 链接与锚点：`check_links.py`（内锚失效 / 第三方外链）；桌面定稿的锚以 **md2html 渲染后的 HTML 真实 id 集合**校验（自写 slug 校验器在整文件上会误报，弃用）；
2. 结构与签认：`check_docs.py --closure`（批次文档齐备、签认字段合规）；
3. 定制点：`gen_customizations.py --strict`（本批次零上游改动，预期 0 warning）；
4. 一致性：`audit_manual.py --pdf <桌面定稿 md>`（32 章逐章一致、锚点、外链、品牌、目录）；
5. 推送前自检：`verify.py --smart --paths aixcoding/manual`（阶段 B 强制）。

## 覆盖矩阵

| 验收标准 | 验证手段 | 证据落点 |
|---|---|---|
| 安装章表格 5 行平台条目（旧包名清零由发布清单管理）、下载页新址、各平台核对方法（uname -m/系统类型/关于本机） | grep 断言（旧包名/homepage 旧址清零、平台名与核对方法在位） | verification.md |
| 启动章三步话术、无 Git 建议段、无耗时说明 | grep 断言 | verification.md |
| 构建信息章 0.38.2 新包名、无悬空引用 | grep 断言 + check_links PASS | verification.md |
| settings.md `session.title.auto` 本 PR 保持 `true`（`false` 随发布线交付） | grep 断言 | verification.md |
| 手册树 0.38.1 残留 0 | git grep 全树 | verification.md |
| 桌面定稿一致性 | audit_manual.py 全绿 | verification.md |
| 批次文档结构合规 | check_docs.py --closure | verification.md |

## 不在范围

- 上游 CI（aixcoding-tests.yml / ci.yml）——本批次零代码、零上游文件；
- wheel 重建与捆绑校验——manual 经 force-include 进 wheel，内容变更由 CI 构建时自然带入，本批次不做本地重建（与 0.38.0 批次同口径）。
