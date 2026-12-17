# 验证：模型配置目录作用域隔离（model-profile-scope-dir）

> 追加不删旧。命令均为本批实施后在本机（macOS / zsh）实际执行，输出摘要见下。

## 2026-12-17 实施后首轮

### 新增行为锚定测试

```
uv run pytest aixcoding/tests/models/test_model_profile_scope_paths.py -n0 -q \
  --basetemp=<workspace>/.pytest_fix_<ts>
```
结果：`10 passed in 2.54s`。覆盖三档取值、未知值回退（含空串/大小写变体）、
三消费点同目录、state 同目录、两挂点 import-error/helper-raise 降级、AC6 隔离断言、
warning 主卷 + detail 卷双写。

### 上游相关测试（改动触及的读/写链）

```
uv run pytest tests/service/profiles/models -n0 -q -m "not integration and not gc_calibration" --basetemp=<...>
uv run pytest tests/app/tui/screens/main/test_workflow_regressions.py -n0 -q -m "not integration and not gc_calibration" --basetemp=<...>
```
结果：`261 passed in 74.38s`、`18 passed in 93.89s`。无回归。

### 定制套件（全集，单进程）

```
uv run pytest aixcoding/tests -n0 -q -m "not integration and not gc_calibration" --basetemp=<...>
```
结果：`1817 passed, 49 skipped, 7 failed in 193.59s`。7 个失败**全部为沙箱环境问题、与本批无关**：
6 个 `telemetry/test_binary_cd.py` 因本机缺 GNU `sha256sum`（`sha256sum: command not found`）；
1 个 `internal_installer/test_install_internal_mirror_scripts.py` 因沙箱 safe-delete 清理临时目录时
trash 失败（`FSPathMakeRefWithOptions failed (status -43)`）。两者均为 CI（Linux/macOS 原生环境）
可正常执行的用例，本批未触碰相关代码。

### 门禁

```
uv run ruff check --no-fix <5 changed files>        → All checks passed!
uv run ruff format --check <5 changed files>        → 5 files already formatted
uv run python aixcoding/tools/gen_customizations.py --strict  → check OK — 163 rows / 250 markers / 0 warnings
uv run python aixcoding/tools/check_docs.py          → OK (39 ADR / 64 design / 62 self-review)
```

### 未能执行

- `chrys_test.py --smart`：xdist `-n 8` 在本沙箱启动时反复被 SIGTERM/SIGKILL（worker 起不来），
  改为上述等价的**单进程直接 pytest**（上游 model 链 + 定制全集）覆盖其选取范围。CI 仍以完整门禁为准。
- `--basetemp` 必须指向工作区内新建目录：沙箱 shim 在系统临时目录建 `pytest-of-unknown` 时抛 EEXIST。

## 实施期偏差注记（不触发重签）

- **warning 输出去掉显式 stderr print**：design/ADR 写的是"stderr stays + 双写"。实现改为纯
  `logging`（主卷 `aixcoding.models` + detail 卷 `aixcoding.detail.models`），依赖 stdlib `lastResort`
  在 sink 未就绪时把 WARNING 打到 stderr——可见性不变，但避免新增 R13 的 T201 文件级豁免（config
  loader 的同类 print 靠 `# ruff: noqa: T201` 先例，本批不新增豁免）。属实现细节微调，行为契约
  （用户可操作配置错误双写两卷）不变。
- **上游 diff 行数**：R2 清单预估各 +5/−2；实际各 +8/−2（含 lazy import 的 `try/except` 结构行）。
  差异在函数体内，未扩大文件数或耦合面，不触发 R2 重签。

## 2026-12-17 第二 AI 审核后修复轮

第二 AI 审核报 2 项阻断 + 若干小问题。处置如下（R2 清单内容不变，不触发重签）：

- **阻断 1 — R2 标题门禁读不到表**：`design.md` 的 R2 表标题原为
  `## 上游改动清单（R2；获批后本表即批准记录）`，`check_r2_diff` 只认两种字面标题，
  故本批清单未被读取（`serializer.py` 被判未授权）。改为 `## 上游改动清单（R2）`，
  表格内容与签认字段一字未动。复验 `check_r2_diff --base <PR base>` 见下。
- **阻断 2 — 缺 `self-review.md`**：流程下一步，见本批 `self-review.md`（签认栏由责任人本人填）。
- **小问题已修**：
  - 测试名与 test-plan 对齐：`test_hook_falls_back_when_helper_raises` →
    `test_upstream_hook_falls_back_when_helper_fails`；并补 `serializer` 挂点抛错降级断言，
    使 test-plan AC5「两处挂点都覆盖」名副其实。
  - warning 去重：`model_profiles_dir()` 对同一非法值每进程只告警一次（模块级 `_warned_scopes`），
    避免一次请求内多次读写同步时刷屏；测试 fixture 重置该集合保证用例独立，
    `test_unknown_scope_warns_and_falls_back` 断言同值仅 1 条主卷告警。
- **小问题不修（留档，责任人可在签认时推翻）**：
  - 上游 `registry.py` / `serializer.py` / `schema.py` / `catalog.py` 的 docstring 仍写
    `~/.chrys/models/`。理由：改 docstring 会扩大 R2 上游 diff，与本批「最小上游改动」目标冲突；
    这些 docstring 描述的是上游默认行为（未设作用域时确实落在 `models/`），在定制作用域下由
    helper 覆盖，不构成行为矛盾。上游 docstring 属上游文件，改动需纳入 R2 审批。
  - 桌面端若仍直写 `~/.chrys/models/`，需其仓库同步改按作用域写入 `aixcodingDesktopModels/`，
    否则两端读写目录不一致。责任人 2026-12-17 裁决：**由桌面端保证**，本仓不改动、不验证。

### 修复轮复验命令与结果

```
uv run pytest aixcoding/tests/models/test_model_profile_scope_paths.py -n0 -q --basetemp=<workspace>/<new>
uv run ruff check --no-fix <changed files>
uv run ruff format --check <changed files>
uv run python aixcoding/tools/check_r2_diff.py --base <PR base>
uv run python aixcoding/tools/check_docs.py
```
实际结果（2026-12-17，本机 macOS）：

```
uv run pytest aixcoding/tests/models/test_model_profile_scope_paths.py -n0 -q --basetemp=<workspace>/.pytest_sr_<ts>
  → 10 passed in 1.49s
uv run ruff check --no-fix <5 changed files>   → All checks passed!
uv run ruff format --check <5 changed files>   → 5 files already formatted
uv run python aixcoding/tools/check_r2_diff.py --base HEAD
  → check_r2_diff: base=HEAD changed=12 upstream_changed=2 approved_pool=150
    approved: src/chrys/service/profiles/models/registry.py (changed)
    approved: src/chrys/service/profiles/models/serializer.py (changed)
    check_r2_diff: OK
uv run python aixcoding/tools/check_docs.py
  → OK (39 ADR / 64 design / 63 self-review)
uv run python aixcoding/tools/gen_customizations.py --strict
  → check OK — 163 rows / 250 markers / 0 warnings
uv run python aixcoding/tools/check_docs.py --closure
  → FAILED with 1 error(s): self-review.md draft forbidden by closure（唯一剩余项，
    责任人签认后立即清零，属流程预期）
```

B1 结论：`check_r2_diff` 现明确列出本批两处上游改动（registry / serializer）均为 approved，
不再误报 serializer 未授权；标题修复生效，R2 清单内容未变。

## 遗留

- 早期记录的空临时目录 `.pytest_fix_1797478679/` 已由第二 AI 清除，无需处理。
- `--closure` 在责任人签认 `self-review.md` 前会报 1 条草案缺件，属流程预期，签认后清零。

## 2026-12-17 PR #189 评审后修复轮

按评审建议修订：读写分离降级、`AIXCODING_MODEL_PROFILES_SCOPE` 改名、helper 移 kernel、
新增故障注入测试、新增 ADR（`model-profile-scope-dir--write-isolated-fallback`，草案待责任人签认）。

```sh
uv run pytest aixcoding/tests/models aixcoding/tests/catalog -q -n 0 -p no:cacheprovider
uv run ruff check --no-fix src/chrys/kernel/aixcoding/model_paths.py src/chrys/service/aixcoding/models/catalog.py src/chrys/service/profiles/models/registry.py src/chrys/service/profiles/models/serializer.py aixcoding/tests/models/test_model_profile_scope_paths.py
uv run ruff format --check src/chrys/kernel/aixcoding/model_paths.py src/chrys/service/aixcoding/models/catalog.py src/chrys/service/profiles/models/registry.py src/chrys/service/profiles/models/serializer.py aixcoding/tests/models/test_model_profile_scope_paths.py
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys/kernel/aixcoding/model_paths.py src/chrys/service/aixcoding/models src/chrys/service/profiles/models
uv run python -m compileall -q src/chrys/kernel/aixcoding src/chrys/service/aixcoding/models src/chrys/service/profiles/models
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_aixcoding_cli HEAD)"
uv run python aixcoding/tools/check_r3_markers.py --base "$(git merge-base origin/main_aixcoding_cli HEAD)"
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_docs.py
```

结果：
- `aixcoding/tests/models` + `aixcoding/tests/catalog`：**146 passed**（其中作用域路径测试 18 passed；最终计数，首轮 142/14 已过时并已修正）
- Ruff check/format：All checks passed / 5 files already formatted
- Ty 三平台：All checks passed；compileall OK
- `check_r2_diff: OK`（R2 清单仍为两上游文件）；`check_r3_markers: OK`；
  `gen_customizations --strict`：163 rows / 250 markers / 0 warnings
- `check_docs`（默认）：OK；`check_docs --closure` 仅因新 ADR 状态为「草案」报错，
  待责任人本人编辑头部签认后清零（符合 R10，AI 不代填）。
- 已知测试隔离修复：`aixcoding/tests/catalog` 既有用例原只 mock `catalog_directory`，
  新增写侧入口后同步 mock `catalog_write_directory`，防止测试写入真实 `~/.chrys/models`。

## 2026-12-17 PR #189 复审（head `521749cd`）处置

本轮已落地的修复（无需扩 R2）：
- **`apply_catalog` 内部读写目录不一致**：新增 `_read_catalog_state_at(path)` 私有函数，
  `apply_catalog` 的 `previous_state` 改为从已解析的写侧 `directory / STATE_FILENAME` 读取，
  不再走读侧 `catalog_state_path()`；公共 `read_catalog_state()` 行为不变。
  新增回归测试 `test_apply_catalog_reads_previous_state_from_write_directory`
  （读写目录显式分叉，断言 `previous_profile_ids` 来自写侧、写侧 state 更新、读侧 state 不动）。
- **文档不实/过时表述**：修复 `verification.md:71` 行尾空格；`self-review.md` 的测试数量
  14→15、新 ADR 签认状态、R10 重签结论；`design.md` 正文中「新 ADR 待责任人签认」与新 ADR
  已确认状态对齐。

复验（2026-12-17，本机 macOS）：
```
uv run pytest aixcoding/tests/models/test_model_profile_scope_paths.py aixcoding/tests/catalog -q -n 0
  → 144 passed in 65.32s
uv run ruff check <catalog.py + scope test>      → All checks passed!
uv run ruff format --check <同上>                → 2 files already formatted
uv run python aixcoding/tools/check_docs.py      → OK (40 ADR / 64 design / 63 self-review)
```

待责任人裁决（未改动）：
- 评审 blocker：`design.md` R2 清单变更需责任人本人重签（AI 不代填签认字段）。
- 评审 major：上游挂点内联作用域判断外置到 kernel helper（会变更 R2 清单描述，需先重签 design）。
- 评审 minor 4/5：ACP 错误类别（需扩 R2 至 `session_manager.py`）、ADR 理由补句。

### 责任人指示「按推荐的来」：选项 A 实施

- 新增 `src/chrys/kernel/aixcoding/model_scope.py`（kernel 档，仅标准库 + lazy `get_platform`）：
  `SCOPE_ENV`、`DEFAULT_SCOPE`/`DESKTOP_SCOPE`、`DIR_BY_SCOPE`、`default_fallback_dir() -> Path | None`
  （仅默认作用域未设置/`icoding` 返回 `config_dir/models`，显式非默认/未知 scope 返回 `None`）。
- `model_paths.py` 改为相对导入复用 `model_scope` 常量（仍导出 `SCOPE_ENV`，行为不变）。
- 两处上游挂点 `except` 改调 `model_scope.default_fallback_dir()`，环境变量名与默认作用域判断
  不再出现在上游（`rg` 确认 `AIXCODING_MODEL_PROFILES_SCOPE` 仅存在于 kernel/aixcoding）。
  `model_paths` import 失败时，同包 `model_scope` 仍可导入：默认 scope 回退 `models`，显式
  非默认 scope 重新抛出原 `ImportError`（保留既有测试语义）。
- `catalog._catalog_dir()` 两处 `except` 同步改用 `default_fallback_dir()`；`apply_catalog` 已按写侧
  目录读取 previous state。
- ADR 理由节补读回退可见性副作用（minor 5）；ADR 后果节与 design 方案概述/R1 细则/定制包表
  同步 `model_scope.py` 落点；design R2 两行改为调用 `default_fallback_dir()`、预估 +12/−3，
  需责任人本人重签（AI 不代填）；`self-review.md` 同步本段处置。
- 新增测试 `test_default_fallback_dir_only_for_default_scope`（默认/显式/未知 scope 三分支）。

复验（2026-12-17，本机 macOS）：
```
uv run pytest aixcoding/tests/models aixcoding/tests/catalog \
  tests/service/profiles/models tests/architecture/test_layering.py -q -n 0 -p no:cacheprovider
  → 629 passed in 52.46s
uv run ruff check <6 changed py files>           → All checks passed!
uv run ruff format --check <同 6 files>          → 6 files already formatted
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys
  → 三平台均 All checks passed!
uv run python aixcoding/tools/check_r2_diff.py --base <merge-base>   → OK (upstream_changed=2)
uv run python aixcoding/tools/check_r3_markers.py --base <merge-base> → OK (marker_checked=2)
uv run python aixcoding/tools/gen_customizations.py --strict → 163 rows / 250 markers / 0 warnings
uv run python aixcoding/tools/check_docs.py [--closure]      → OK
```
仍待处置：design R2 清单两行更新后需责任人本人重签；minor 4（ACP 错误类别扩 R2 至
`session_manager.py`）未改，待裁决是否本 PR 处理或 follow-up；CI 需推送后确认 macOS job 全绿。

### minor 4 处置（责任人 2026-12-17 指示：本批改动导致则按推荐修改）

> 已撤回：本节描述的 `session_manager.py` 改动因「不新增上游改动」约束已全部回退，以下仅作历史
> 记录；现行状态以下文「2026-12-17 最终收口」为准（ACP 错误类别列为 follow-up）。

结论：**是本批引入的 `ModelProfileScopeError` 导致的**。此前未知作用域概念不存在；本批
`write_model_profile`/`delete_model_profile` 经 `save_model_profile`/`delete_model_profile` 抛
`ModelProfileScopeError`，`server._request_error` 仅将 `AcpSessionError` 映射为 `invalid_params`，
其余归 `internal_error`。

修复：
- `src/chrys/app/acp/session_manager.py`（新 R2 行 3，+14/−2）：`write_model_profile` /
  `delete_model_profile` 在 save/delete 调用处 lazy import `ModelProfileScopeError` 并捕获转
  `AcpSessionError(str(exc))`；`_request_error` 后续路径归 `invalid_params`（-32602）。
- 新增两处 `# AIxCoding model scope: refused unknown scope is invalid_params ...` marker，
  在 design「定制点登记预告」登记 `model-profile-scope-dir:acp-scope-refusal`（预期计数 2）。
- 新增回归测试 `test_acp_model_profile_write_delete_map_unknown_scope_to_acp_session_error`；
  requirements AC3、test-plan 覆盖矩阵、design R2/概览/R1 细则同步。

复验（2026-12-17，本机 macOS）：
```
uv run pytest aixcoding/tests/models aixcoding/tests/catalog \
  tests/app/acp/test_session_manager_profiles.py -q -n 0 -p no:cacheprovider
  → 245 passed in 6.53s
uv run ruff check <session_manager.py + scope test>    → All checks passed!
uv run ruff format --check <同上>                      → 2 files already formatted
uv run python aixcoding/tools/check_r2_diff.py --base <merge-base>    → OK (upstream_changed=3)
uv run python aixcoding/tools/check_r3_markers.py --base <merge-base> → OK (marker_checked=3)
uv run python aixcoding/tools/gen_customizations.py --strict
  → 164 registration rows / 252 markers / 0 warnings
uv run python aixcoding/tools/check_docs.py [--closure] → OK
```

待责任人：design R2 清单已含 3 行（两目录挂点描述/行数更新 + session_manager 新行），按 R10
需责任人本人重签；CI 需推送后确认 macOS job 全绿。

## 2026-12-17 最终收口（责任人约束：不新增上游改动；仅允许当前分支已改上游的修改）

对两份评审的处置结果（当前保留的改动）：
- **评审 1 major（上游内联作用域判定）**：已收口为选项 A（仅改已有上游 `registry.py` / `serializer.py` +
  新增定制 `model_scope.py`；`model_paths.py` 复用常量）。
- **评审 1 major（apply_catalog 读写分叉）**：已收口（`previous_state` 从写侧已解析目录读取；
  `write_catalog_state` 支持传入已解析 `directory`）。
- **评审 2 高 1（apply_catalog 无条件 import 破坏默认 scope 降级）**：已收口（import 与写侧异常转换
  移入 `_catalog_dir()`，`apply_catalog()` 不再提前 import；新增真实入口 import 故障测试
  `test_apply_catalog_import_failure_degrades_only_for_default_scope`，覆盖默认 scope 写回退、
  desktop/未知 scope 转 `ModelCatalogError` 且共享目录零变化）。
- **评审 2 高 2（TUI 新建/克隆/自动建档异常）与评审 1 minor 4（ACP 错误类别）**：按责任人指示
  **不新增上游文件**，已撤回 `session_manager.py`、`screen.py` 的改动及相关测试/登记/文档声明，
  在 `requirements.md` 开放问题与 ADR 已知限制中记为 follow-up（数据安全仍由写侧拒绝保证）。
- **评审 2 minis**：`model_paths.py` 写侧 warning 文案改为「拒绝写入或同步」；显式非默认 scope +
  helper 失效时 TUI 启动 fail-fast 已写入 ADR；验证文档过时计数与行尾空格已修正。
- 未处理（环境/流程）：design R2 两行更新后需责任人本人重签（ADR 正文亦有更新，建议一并重签）；
  两套 CI 的 macOS job 取消需推送后重跑取得全绿；新提交需按规范补 body 五要素。

复验（2026-12-17，撤回后本机 macOS）：
```
uv run pytest aixcoding/tests/models aixcoding/tests/catalog \
  tests/service/profiles/models tests/architecture/test_layering.py -q -n 0 -p no:cacheprovider
  → 630 passed in 51.51s
uv run pytest aixcoding/tests/models aixcoding/tests/catalog --collect-only -q
  → 146 tests（作用域路径文件 18 tests）
uv run ruff check/format --check <7 changed py files>   → All checks passed / 7 files formatted
git diff --check                                         → clean
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys
  → 三平台 All checks passed
uv run python aixcoding/tools/check_r2_diff.py --base <merge-base>   → OK（upstream_changed=2）
uv run python aixcoding/tools/check_r3_markers.py --base <merge-base> → OK（marker_checked=2）
uv run python aixcoding/tools/gen_customizations.py --strict → 163 rows / 250 markers / 0 warnings
uv run python aixcoding/tools/check_docs.py [--closure]     → OK
```
当前上游改动仅 `registry.py` / `serializer.py`（均在本分支既有 R2 清单内）；`session_manager.py`
与 `screen.py` 已与 HEAD 逐字一致（`git diff -- src/chrys/app` 为空）。
