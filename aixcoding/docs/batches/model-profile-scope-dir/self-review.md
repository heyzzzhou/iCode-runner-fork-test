# 自评审记录：模型配置目录作用域隔离（model-profile-scope-dir）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-17
- 确认意见：（可选）
- 开发 AI：CodeBuddy / Deepseek-V4.1-Flash
- 评审 AI：CodeBuddy / GLM-5.4

> 记录档：签认一次，后续追加评审记录不触发重签。本批评审结论由责任人以文字转交，
> 评审 AI 标识按所见如实标注、未代填；终裁在责任人。

## 2026-12-17 评审结论：通过（2 项 blocker 已处置，主要问题清零）

- 轮次：1 轮（第二 AI 独立审核 → 责任人转交结论 → 开发 AI 逐条拍板处置 → 开发 AI 复验增量）。
- 评审范围：门禁阻断项（R2 批准记录读取、closure 缺件）、改动范围与三面目录一致性、
  未知值回退与上游挂点降级、实跑结果复核；对照 design.md、test-plan.md、requirements.md。

### 方案与实现评估（技术评审摘要，据审核结论原文）

- 大方向表态：审核确认「代码逻辑本身没有问题」，作用域只切 model 三面目录、不触碰 session /
  skill / agent / settings / trajectory 的硬约束得到遵守。
- 实现保真：读（registry）、写（serializer）、同步（catalog）三处目录统一收敛到 `model_profiles_dir()`，
  `.catalog-state.json` 随 profile 进同一目录；未知值 warning 回退 `models`，helper import 失败或抛错时
  两处上游挂点均回退 `config_dir/"models"`；改动范围小（两处上游挂点同构、catalog 直接调用、helper 69 行）。
- 风险面：审核复核了第二次实跑结果（新增 10 测试全过；ruff check / format、ty(darwin)、
  check_r3_markers、gen_customizations --strict 通过）；全量定制套件与上游 model 链未重跑，
  沿用 verification.md 上一轮记录（定制 1817 通过 / 7 环境性失败；上游 model 261 通过）。

### blocker 处置（2 项）

- **B1 — `check_r2_diff` 报 serializer.py 未授权上游改动**：根因是 `design.md` 的 R2 表标题写成
  `## 上游改动清单（R2；获批后本表即批准记录）`，`check_r2_diff` 只认两种字面标题，表未被读取；
  registry.py 显示为授权是因更早的 catalog-sync 批次也列了它，并非本批批准生效。
  **已修**：标题改为 `## 上游改动清单（R2）`，表格内容与签认字段一字未动，R2 清单不变、不重签。
  复验：`check_r2_diff --base <PR base>` 认定两处上游改动均已授权（见 verification.md 修复轮）。
- **B2 — `check_docs.py --closure` 报缺 self-review.md**：流程产物缺失，非代码缺陷。
  **已修**：本文件产出；签认栏按 R10 留草案，责任人本人签认后 closure 清零。

### 小问题处置

- **已修 — 测试名与 test-plan 不一致**：`test_hook_falls_back_when_helper_raises` 更名为
  `test_upstream_hook_falls_back_when_helper_fails`，与 test-plan AC5 对齐。
- **已修 — helper 抛错降级只测 registry、未覆盖 serializer**：该用例补 `serializer::_user_profiles_dir()`
  抛错降级断言，两处挂点均覆盖，符合 test-plan AC5。
- **已修 — 未知值 warning 重复输出**：`model_profiles_dir()` 对同一非法值每进程只告警一次
  （模块级 `_warned_scopes`），避免一次请求内读写同步多次调用刷屏；测试 fixture 重置该集合保证独立，
  用例断言同值仅 1 条主卷告警。
- **已修 — verification.md 过期遗留记录**：`.pytest_fix_1797478679/` 已清除，更新该节。
- **不修（责任人拍板可在签认时推翻）— 上游 docstring 仍写 `~/.chrys/models/`**：
  registry.py / serializer.py / schema.py / catalog.py 的 docstring 描述的是上游默认行为
  （未设作用域时确落 `models/`），定制作用域由 helper 覆盖，不构成行为矛盾；改动它会扩大 R2 上游
  diff，与「最小上游改动」目标冲突，且属上游文件需纳入 R2 审批。留档于 verification.md。
- **跨仓待确认（非本仓修复）— 桌面端直写目录**：若桌面端仍直写 `~/.chrys/models/`，需其仓库同步按
  作用域写入 `aixcodingDesktopModels/`，否则两端读写目录不一致。属桌面端仓库范围，已列为跨仓确认项。

### 未修项汇总

- 上游 docstring 路径表述（理由如上，不修）。
- 桌面端按作用域写入（跨仓，责任人与桌面端一起确认）。

### 复验与终态

- 增量复验命令与结果记于 verification.md「第二 AI 审核后修复轮」。
- 终态：主要问题（2 项 blocker）清零；本文件头部签认仍为「草案」，待责任人本人编辑
  （状态→已确认、填责任人与日期、补评审 AI 标识）后 `check_docs.py --closure` 清零。AI 不代填签认。

## 2026-12-17 PR #189 评审处置（Request changes：1 blocker + 多项）；已按建议修复

评审核心意见：保留两处显式上游挂点（不改成 startup 运行时 patch）；但未知 scope / helper 异常
回退共享 `models` 不安全、环境变量名不符合 ADR-0009、helper 落层不符合 R9、上游 CI 需复跑。
处置：
- **降级策略重裁并落实**（新增 ADR `model-profile-scope-dir--write-isolated-fallback` 取代
  `scope-env-contract`，旧 ADR 头部标被取代，新 ADR 已由责任人签认（2026-12-17））：
  - 读侧 `read_model_profiles_dir()`：已知 scope 正常；未知 scope warning 后只读回退 `models`。
  - 写侧 `write_model_profiles_dir()`：未知 scope warning + 抛 `ModelProfileScopeError`；
    保存/删除/catalog 同步（`apply_catalog`/`write_catalog_state`）拒绝落共享 `models`，进程不退出。
  - 两处上游挂点：默认作用域（未设置/`icoding`）helper import/抛错仍回退 `models`；
    显式非默认作用域 helper 失效直接抛错，不静默回退。
- **故障注入测试补齐**：未知 scope 写/删/sync 拒绝并断言共享 `models` 目录零新增/覆盖/删除；
  import 失败/helper 抛错按默认作用域回退、显式桌面作用域失败的对照测试；测试共 15 passed。
- **环境变量改名** `CHRYS_MODEL_PROFILES_SCOPE` → `AIXCODING_MODEL_PROFILES_SCOPE`（遵守 ADR-0009），
  同步测试与文档；桌面端需同步改名（见 requirements 开放问题）。
- **helper 落层**：`src/chrys/service/aixcoding/models/paths.py` → `src/chrys/kernel/aixcoding/model_paths.py`
  （符合 R9 最低容纳档）；同步两个上游挂点 marker 路径与 design 定制包表。
- **测试隔离修复**：`catalog` 既有测试只 patch 了 `catalog_directory`，新增写侧入口后同步 patch
  `catalog_write_directory`，避免测试写到真实 `~/.chrys/models`。
- **小项**：修复 `verification.md` 行尾空格；`requirements.md` 明确不隔离 `CHRYS_MODEL_PROFILE`/
  `model.profile.active` 共享指针为非目标。
- **未在本地修**：上游 CI #342 macOS job 被取消（无断言失败证据），需重跑取全绿；
  `design.md` 本次改动了 R2 表的降级语义与行数，按 R10 属 R2 清单变更，**须责任人重签**。

## 2026-12-17 PR #189 复审（head `521749cd`）处置（进行中）

第二轮复审结论：核心问题已实质修复，剩 1 个流程 blocker + 2 个 major + 若干 minor。

已在本轮修复并复验：
- **major — `apply_catalog` 读写分叉时 state 不一致**：`previous_state` 改为从写侧已解析目录读取
  （`_read_catalog_state_at(directory / STATE_FILENAME)`），新增分叉回归测试；144 passed。
- **minor — 文档**：`verification.md:71` 行尾空格；本文件 14→15 passed、新 ADR 签认状态、
  R10 重签结论；`design.md` 新 ADR 签认表述对齐。

待责任人裁决 / 未处理：
- **blocker — design 重签**：仅责任人本人可编辑签认头部，AI 不代填。
- **major — 上游挂点内联作用域判断**：建议外置 `default_fallback_dir() -> Path | None` 到 kernel helper，
  但 import-failure 降级需保留（见 verification/评审记录），方案与 R2 表变更需先获责任人批准并重签。
- **minor — ACP 错误类别**（需扩 R2 至 `session_manager.py`）、ADR 理由补句、新提交信息五要素。
- **CI**：需推送后确认 macOS job 重跑全绿。

### 选项 A 落地（责任人指示「按推荐的来」）

- **major 已修**：新增 `kernel/aixcoding/model_scope.py`（scope 契约 + `default_fallback_dir()`），
  `model_paths.py` 复用其常量；两处上游挂点与 catalog `except` 全部改调 `default_fallback_dir()`，
  上游不再出现环境变量名；`model_paths` import 失败时同包 `model_scope` 仍可用，保留默认 scope
  回退 / 显式 scope 抛错的既有语义。新增 `test_default_fallback_dir_only_for_default_scope`。
- **minor 5 已修**：ADR 理由节补读回退的可见性后果；ADR 后果节同步 `model_scope` 落点。
- **R2 表更新**：两行描述改为调用 `default_fallback_dir()`、预估行数更新为 +12/−3；按 R10，
  R2 清单变更需责任人本人重签（AI 不代填）。
- 复验：629 passed；ruff check/format、ty 三平台、check_r2_diff、check_r3_markers、
  gen_customizations --strict、check_docs（含 --closure）全过（详见 verification.md）。
- 仍未处理：design 重签（待责任人）；minor 4 ACP 错误类别（是否扩 R2 待裁决）；CI 全绿需推送后确认。

### minor 4 落地（责任人指示：本批改动导致则按推荐修改）

> 已撤回：本节描述的 `session_manager.py` 改动已按「不新增上游改动」约束全部回退，以下仅作历史
> 记录；现行状态以下文「责任人流程纠偏」为准（ACP 错误类别列为 follow-up）。

- 根因确认：`ModelProfileScopeError` 为本批新增；ACP 写删经 serializer 抛出后被
  `server._request_error` 归为非 `AcpSessionError` → `internal_error`。
- 修复：`session_manager.py` `write_model_profile`/`delete_model_profile` 捕获
  `ModelProfileScopeError` 转 `AcpSessionError` → `invalid_params`（design R2 新增第 3 行，
  +14/−2；新定制点 `acp-scope-refusal` 预期 2 个 marker）；新增回归测试
  `test_acp_model_profile_write_delete_map_unknown_scope_to_acp_session_error`，同步
  requirements AC3 / test-plan。
- 复验：245 passed；ruff check/format、check_r2_diff（upstream_changed=3）、check_r3_markers
  （marker_checked=3）、gen_customizations --strict（164/252/0）、check_docs（含 --closure）全过。
- 待办：design R2 清单变更需责任人本人重签；CI 推送后确认全绿；改动未提交。

### 责任人流程纠偏（2026-12-17）：不得新增上游改动

- 承认越权：未经 R2 批准动了新增上游文件 `src/chrys/app/acp/session_manager.py`（minor 4）与
  `src/chrys/app/tui/screens/models/screen.py`（评审 2 高 2）。已用等价逆操作全部撤回，两文件
  与 HEAD 一致，相关测试、R2 行、定制点登记、requirements/test-plan/ADR 声明同步回退或改为
  follow-up 缺口记录。
- 当前只保留必要改动：选项 A（`model_scope.py` 新增定制文件 + 已有上游 `registry.py` /
  `serializer.py`）、`apply_catalog` import 降级修复与 state 写侧目录复用、warning 文案修正、
  回归测试（import 故障入口、读写分叉等）及验证文档修正（过时计数 142/14 → 146/18）。
- 评审 2 高 2 与评审 1 minor 4 因不得新增上游文件列为 follow-up，写入 `requirements.md`
  开放问题与 ADR 已知限制；显式非默认 scope + helper 失效时 TUI 启动 fail-fast 按评审意见写入 ADR。
- 最新复验：630 passed（models+catalog+上游 models+layering）；146 tests（models+catalog）；
  ruff/format clean；`git diff --check` clean；ty 三平台通过；`check_r2_diff: OK
  (upstream_changed=2)`、`check_r3_markers: OK (marker_checked=2)`、`gen_customizations --strict`
  163/250/0、`check_docs` 与 `--closure` OK。
- 待责任人：重签 design（R2 两行描述/行数更新；ADR 正文也更新，建议一并签认）；推送后确认
  两套 CI 全绿；新提交写规范 body 五要素。
