# 需求：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。
> 来源：0.38.1 安装包实际发布与手册内容的出入（责任人 2026-12-18 提供发布直链截图指认），承接 user-manual-v0.38.0 批次（PR #171 已合并）。
> 本批次为**事后补录**（改动已于 2026-12-18 在分支 `docs/user-manual-v0.38.2` 实施 12 个提交，本轮按责任人指示落地到发布分支 `main_aixcoding_cli_0.38.2`）。

## 背景与问题

0.38.1 版本发布后，手册与实际发布存在多处出入：

1. **安装包命名**：手册表格写 `aixcoding-cli-windows-x86_64-v<版本号>-setup.exe` 等，实际发布为 `AIxCoding-cli-windows-x64-v0.38.1.exe` 等——前缀大小写（aixcoding→AIxCoding）、平台标识（x86_64/aarch64→x64/arm64）、Windows 无 `-setup` 后缀、Linux 拆 x64/ARM64 两个 .deb 均有出入。
2. **下载页地址**：`http://aicoding.s.bocsys.cn/homepage/#/homeDown/index` 调整为 `http://aicoding.s.bocsys.cn/#/homeDown/index`（去掉 homepage 路径段）。
3. **启动话术**：很多用户安装后不知道如何启动 `aixcoding-cli`——"开始使用"章的启动说明需要简化（删除 Git 建议段、删除两段耗时显示说明、改为"打开终端 → 进入目录 → 输入启动命令"的三步话术）。
4. **版本号**：手册版本号上周定为 0.38.1，责任人 2026-12-18 裁决为错误，应为 **0.38.2**（0.38.2 发布分支 `main_aixcoding_cli_0.38.2` 已在准备，构建信息章示例需同步）。
5. **settings 跟进**：0.38.1 发布分支已将 `session.title.auto` 默认值改为 `false`（代码提交 `1217cd99`），手册 `reference/settings.md` 需同步。

另产出桌面交付物《AIxCoding-CLI 快速上手手册》（按系统分节的启动/登录/对话速查，去 AI 化文风），不进仓库。

## 目标与非目标

- 目标：
  - 安装章恢复 2026-12-08 责任人认可的写法结构（下载页 + 安装包表格 + 三平台图形化步骤），仅修正与实际发布的出入：包名 `AIxCoding-cli-<平台>-v<版本号>.deb/.exe/.pkg`（表格 4 行拆 6 行）、版本保持 `<版本号>` 占位符、下载页新址；
  - 启动章话术简化：删除 Git 建议段；改为"打开终端（Windows 的 PowerShell）输入 `aixcoding-cli` 启动 → 进入指定工作目录（`cd <working-directory>`）→ 再输入启动命令"；删除两段耗时显示说明；
  - 构建信息章：校验示例更新为 0.38.2 新包名（`AIxCoding-cli-windows-x64-v0.38.2.exe` / `AIxCoding-cli-linux-x64-v0.38.2.deb`），占位符段按三平台拆分，悬空引用"README 安装表"改为指向安装章小节锚；
  - `reference/settings.md`（zh/en）：`session.title.auto` 默认值 `true` → `false`；
  - 版本号 0.38.1 → 0.38.2：构建信息章示例、分支名（`docs/user-manual-v0.38.1` → `docs/user-manual-v0.38.2`）、桌面定稿（封面 v0.38.2、修订历史行）；
  - 手册门禁全绿（链接、锚点、audit）。
- 非目标：
  - 不动上游文件（`docs/`、`src/`、`pyproject.toml` 等，R2 不触发）；
  - `pyproject.toml` 已随发布分支更新为 0.38.2（提交 8fd3b763），与手册版本一致；
  - 英文侧不做翻译再创作，机械镜像中文改动；
  - 不把发布分支整体合入手册分支（避免手册 PR 带代码提交）；发布分支合回 main 后另行对齐。

## 用户场景

- 场景 1：内网用户按手册安装 0.38.2 版本——安装章的安装包名称、下载页入口必须与实际发布一致，否则用户找不到安装包。
- 场景 2：用户装完不知道从哪里启动——启动章的三步话术（打开终端 → 进入目录 → 输入命令）直接回答"装完之后敲什么"。
- 场景 3：用户校验下载的安装包——构建信息章的示例文件名必须与实际发布包名一致。

## 验收标准

- [x] 安装章（zh/en）：表格 6 行、包名 `AIxCoding-cli-*`、下载页新址、图形化步骤保留、验证/卸载小节完整；
- [x] 启动章（zh/en）：无 Git 建议段、三步话术、无耗时显示说明；
- [x] 构建信息章（zh/en）：示例 0.38.2 新包名、占位符段三平台、无悬空引用；
- [x] settings.md（zh/en）：`session.title.auto`——本 PR 保持默认值 `true`（与合并基线代码 default=True 一致）；发布分支 1217cd99 的 `false` 随发布线合回 main 时交付；
- [x] 手册树 0.38.1 残留 0；
- [x] `check_links.py` PASS、桌面定稿锚失效 0、`audit_manual.py` 全绿；
- [x] 桌面定稿落位 `20261210\0.38.2更新后\`（封面 v0.38.2、修订历史行 0.38.2）。
