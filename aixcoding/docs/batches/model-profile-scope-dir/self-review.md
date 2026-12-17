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
