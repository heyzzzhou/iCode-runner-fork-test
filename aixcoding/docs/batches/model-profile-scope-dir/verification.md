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
- `aixcoding/tests/models` + `aixcoding/tests/catalog`：**142 passed**（其中作用域路径测试 14 passed）
- Ruff check/format：All checks passed / 5 files already formatted
- Ty 三平台：All checks passed；compileall OK
- `check_r2_diff: OK`（R2 清单仍为两上游文件）；`check_r3_markers: OK`；
  `gen_customizations --strict`：163 rows / 250 markers / 0 warnings
- `check_docs`（默认）：OK；`check_docs --closure` 仅因新 ADR 状态为「草案」报错，
  待责任人本人编辑头部签认后清零（符合 R10，AI 不代填）。
- 已知测试隔离修复：`aixcoding/tests/catalog` 既有用例原只 mock `catalog_directory`，
  新增写侧入口后同步 mock `catalog_write_directory`，防止测试写入真实 `~/.chrys/models`。
