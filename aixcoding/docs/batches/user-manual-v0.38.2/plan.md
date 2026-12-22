# 任务清单：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**事后补录（实施 2026-12-18）**：手册内容已在分支 `docs/user-manual-v0.38.2` 实施并提交（12 个提交，0376c40e…c31b89d1），桌面定稿已重出并通过 audit；本轮按责任人指示把内容落地到发布分支 `main_aixcoding_cli_0.38.2`，并新建本批次六件套。

**签认后增量（2026-12-21）**：d9cf0085（启动章切换目录改 `/chdir`、验证安装段按平台列点、chrys 命令提法清零）；两轮独立评审（ZCode/GLM-5.4）findings 全部处置——B1/B2/B3 重写三段、S1-S8 修、K1 skill 修正、QS1-QS8 快速手册修、R2-1 提交重出；见 self-review.md 与 verification.md。

**遗留项处置与收尾（2026-12-21）**：评审 AI（ZCode / GLM-5.4）实施、开发 AI（CodeBuddy / GLM）复审通过；提交 `55cf5389`（手册 4 文件 + 批次文档 3 件）、`9026e42f`（design 重签 + 开发 AI 复审记录）；已推送。

## 待办

- [x] 安装章修正（zh/en）：12-08 结构恢复 + 包名 `AIxCoding-cli-*`/x64-arm64/无 setup + 六行表 + 下载页新址；图形化步骤与验证/卸载小节完整（7d5db441、113882b8）
- [x] 启动章话术简化（zh/en）：删 Git 建议段、三步话术、删两段耗时显示说明（0d9c4cba、f9f88c9f、55c2fd15）
- [x] 构建信息章（zh/en）：0.38.2 新包名示例、占位符段三平台、悬空引用改指安装章锚（5a41b3e4、a73eea2b、c31b89d1）
- [x] settings.md（zh/en）：`session.title.auto`——1fc28563 曾改 `false`（同步 0.38.1 发布分支），d0329aaf 按 Codex blocker-2 回退 `true`（与合并基线代码 default=True 一致）；`false` 随发布线合回 main 时交付
- [x] 版本号修正 0.38.1→0.38.2（c31b89d1，责任人 2026-12-18 裁决）
- [x] 桌面定稿重出：`20261210\0.38.2更新后\`（md+pdf，50 书签，audit 全绿）
- [x] 快速上手手册产出：桌面《AIxCoding-CLI快速上手手册.md》（桌面交付物，不进仓库）
- [x] 手册内容落地到 `main_aixcoding_cli_0.38.2` 并提交（fc46c386，4 文件对齐）
- [x] 批次六件套提交（5cc1c31f，事后补录）
- [x] `check_docs.py --closure` / `gen_customizations.py --strict` 门禁——closure 2 个草案错误（design/self-review 待签认，签认后转绿）；strict **7 个** error 全部为同事 skip_ci 批次 cd.yml marker 未登记（既有问题，非本批次；逐字输出见 verification.md）
- [x] `verify.py --smart --paths` 推送前自检——custom 段失败属本机环境差异（pytest 临时目录装入点 WinError 448），upstream 段通过且无适用测试；本批次纯文档，内容门禁全绿
- [x] 责任人签认 design.md / self-review.md（2026-12-21，本人编辑；两件签认均落 59fc35df，c88c3565 为签认后的 design 正文修订）
- [x] 双 AI 评审——第一至五轮已完成（评审 AI ZCode / GLM-5.4，记录见 self-review.md）；第六轮遗留项处置为角色互换（评审 AI 实施），开发 AI（CodeBuddy / GLM）已复审本增量并追加记录（复审通过，管线归一化 bug 发现并修复，见 self-review.md 开发 AI 复审记录）
- [x] push——`main_aixcoding_cli_0.38.2` 已推送，本地与远端同为 `9026e42f`。PR 是否另建由责任人定（发布分支的合并口径由责任人定）

## 责任人裁决记录（2026-12-18）

| # | 事项 | 裁决 | 落地 |
|---|---|---|---|
| 1 | 版本号 | 手册版本定 **0.38.2**（上周定的 0.38.1 错误） | c31b89d1 + 桌面定稿 0.38.2更新后 |
| 2 | 安装章写法 | 恢复 12-08 结构，只修实际发布出入（AIxCoding/x64-arm64/无 setup/六行/占位符） | 7d5db441 |
| 3 | 下载页地址 | `aicoding.s.bocsys.cn/#/homeDown/index`（去 homepage） | 7d5db441 |
| 4 | 启动章话术 | 删 Git 建议段；打开终端（Windows 的 PowerShell，删 CMD 与"等"字）→ 进入目录 → 输入启动命令；删两段耗时显示说明 | 0d9c4cba、f9f88c9f、55c2fd15、0e239d85、7486b1cd |
| 5 | 快速上手手册 | 按系统分节、去 AI 化文风，桌面交付不进仓库 | 桌面《AIxCoding-CLI快速上手手册.md》 |

## 责任人裁决记录（2026-12-21）

| # | 事项 | 裁决 | 落地 |
|---|---|---|---|
| 1 | 第三轮 F1–F4 遗留项 | 评审 AI（ZCode / GLM-5.4）实施、开发 AI 复审；范围四类全选 | 已实施并提交 `55cf5389`（见 self-review.md 遗留项处置节） |
| 2 | PDF 10 处跨章链接死链（本轮新发现） | 实施 AI 按责任人"尽快处理完成"的指示一并修复（AI 理解为授权） | 桌面定稿已重出，280 条链接全部为文档内跳转 |
| 3 | 补 PDF 链接门禁 | 同意 | 已补：`audit_manual.py` 检查 G（定稿链接必须是页内锚点）、`add_bookmarks.py` 写入前校验链接注释；两者均用修复前文件证明可报红 |
| 4 | skill 多份拷贝合并为一份 | 同意 | 实为四份（`.zcode`、`.codebuddy`、`.claude`、`.chrys`），已全部同步。**未做物理合并**：四个工具是否识别联接目录无法在此验证，不识别则该工具丢失整份规则；改为 audit 检查 H（拷贝不一致即报红）。物理合并待责任人确认后另做 |
| 5 | 修订历史行补全要点 | 同意 | 已改并重出桌面定稿（150 页、50 书签） |
| 6 | design.md 两处正文小改 | 同意 | 正文由评审 AI 改、头部由责任人本人重签（确认意见"再提处理，已确认"），随 `9026e42f` 提交 |
| 7 | 安装章图形化步骤恢复与表格平台化（Codex blocker-1 被责任人修订） | 责任人 2026-12-22 裁决：实际发布的 0.38.2 安装包向导界面即含图形化步骤（回答评审待决项 1——以实际为准）；恢复旧版图形化步骤（含智能应用控制关闭，不含被 reject 的"需重装 Windows"句）；安装包表格仅保留平台列（麒麟/统信/Windows ARM/Windows Intel-AMD/macOS M 系列/macOS Intel）；平台顺序调整为银河麒麟/统信→Windows→macOS | 已实施（zh/en，提交见 git log） |
| 8 | Codex 第四轮 P1/P2 处置 | 责任人 2026-12-22 认可：①P1 保留图形向导、两端异常处理替换为"暂停-核验-求助"（移除关闭智能应用控制步骤，链接构建信息章）；②P2 表格下补 `uname -m` 架构提示、requirements/test-plan 验收依据更新（表格仅列平台、包名由发布清单管理）；③界面差异（setup.iss 与内网包可能不同）改条件措辞"若向导提供这些选项"，原 B1 向导结论改为待核实，不单独定 blocker | 已实施（zh/en） |

## 挂起与备忘

- **第三轮复核 findings（F1–F4）**：已按裁决全部处置并提交（`55cf5389`）；明细见 self-review.md 遗留项处置节。
- **仍待责任人**：skill 物理合并（四份拷贝已同步并由 audit 检查 H 把关；做联接前需确认四个工具都能识别）；拼接脚本是否沉淀为 skill 常驻脚本（self-review.md R7-5）。design.md 重签（`9026e42f`）与开发 AI 复审（见 self-review.md）已完成。

- **发布分支与 main 的手册分叉**：本批次已从发布分支 revert 并迁移至本分支（基于 main）；settings.md 本 PR 保持 `true`（`false` 随发布线 1217cd99 交付），getting-started/build-info/faq 的差异即本批次净变更。
- **0.38.1 tag**：在发布分支 `main_aixcoding_cli_0.38.1`（219c20a8）——历史记录，批次文档（upstream-merge-v0.38.0）中对 `main_aixcoding_cli_0.38.1` 分支名的引用不改。
- **pyproject.toml**：本分支 version="0.38.0"；发布分支已 0.38.2（8fd3b763），合并后对齐（评审 S6/第六轮更正）。
