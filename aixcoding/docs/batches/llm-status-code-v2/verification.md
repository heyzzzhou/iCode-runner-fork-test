# 验证记录：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

> 活文档（不签认）。本记录补充于 2026-12-09，验证基线为 `b79be1be`。命令均在 Windows、Python 3.14.10 开发机实际执行；失败项如实记录。

## 2026-12-09 定制行为测试

```bat
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**142 passed in 3.78s**。

覆盖：8 位码映射、UM/UN 前缀、未知码退化、流内字段拼写、旧形态兼容、带外响应头/契约 A、carrier 挂载与不覆盖、ACP 字段、上游文案优先、模板回退、重试通知、长文案截断、排队日志双码。

## 2026-12-09 上游回归测试

```bat
uv run pytest tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**224 passed in 39.15s**。

覆盖：错误展示、失败事实、i18n oracle、ACP 失败字段与 hint、TUI 错误/重试/子 Agent 暂停追码、模型配置测试按钮。

## 2026-12-09 Lint 与格式

```bat
uv run ruff check --no-fix src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py src/chrys/app/aixcoding/startup src/chrys/service/llm/observer.py src/chrys/foundation/models/failures.py src/chrys/foundation/errors/facts.py src/chrys/foundation/errors/display.py src/chrys/app/acp/errors.py src/chrys/app/tui/screens/main/event_handlers.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n/_error_catalog_oracle_ids.py
uv run ruff format --check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py src/chrys/app/aixcoding/startup src/chrys/service/llm/observer.py src/chrys/foundation/models/failures.py src/chrys/foundation/errors/facts.py src/chrys/foundation/errors/display.py src/chrys/app/acp/errors.py src/chrys/app/tui/screens/main/event_handlers.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n/_error_catalog_oracle_ids.py
```

结果：Ruff **All checks passed**；Format **27 files already formatted**。

## 2026-12-09 类型检查

```bat
uv run ty check --error-on-warning --python-platform win32 src/chrys
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
```

结果：三平台均 **All checks passed**。

## 2026-12-09 定制点登记对账

```bat
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：**214 registration rows / 294 markers / 0 warnings**，对账通过。

## 2026-12-09 统一验证入口

```bat
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py src/chrys/app/aixcoding/startup src/chrys/service/llm/observer.py src/chrys/foundation/models/failures.py src/chrys/foundation/errors/facts.py src/chrys/foundation/errors/display.py src/chrys/app/acp/errors.py src/chrys/app/tui/screens/main/event_handlers.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n/_error_catalog_oracle_ids.py
```

结果：**未通过**。定制全量套件在本机遇到既有环境失败（缺 `pwsh`、Windows 无 macOS symlink 权限），随后 `verify.py` 在输出含替换字符时触发 GBK `UnicodeEncodeError`，未进入完整 Summary。该结果不作为本批次回归通过证据；直接相关测试结果见前两节。

## 2026-12-09 静态复核探针

```bat
uv run python -c "from chrys.service.aixcoding.gateway_status.codes import verdict_for; print(verdict_for('S00QQ008', None)); print(verdict_for('S00QQ099', 429))"
```

结果：

```text
GatewayVerdict(status=400, kind=<ErrorKind.REQUEST_REJECTED: 'request_rejected'>, retryable=False, unified_code='S00QQ008', err_code='')
GatewayVerdict(status=429, kind=<ErrorKind.RATE_LIMITED: 'rate_limited'>, retryable=True, unified_code=None, err_code='S00QQ099')
```

该输出暴露两项待整改问题，详见 `self-review.md`：`S00QQ008` 未保留规范要求的旧码 `INVALID_REQUEST`；未知 `S00QQ099` 的 `unified_code` 为 `None`，带外路径无法按原码记录未知码日志。

## 2026-12-09 文档校验

```bat
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
```

结果：默认校验 **OK**；closure 仅剩 **1 个错误**：`self-review.md` 仍为草案，按 R10 必须由责任人整改复审并签认后才能关闭。缺失文件错误已消除。

## 2026-12-09 Blocker 修复复验

### 1. 行为测试

```bat
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q -p no:cacheprovider
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：目标文件 **39 passed**；相关定制套件 **148 passed**。

新增覆盖：`S00QQ008 → INVALID_REQUEST`、共享旧码反向映射保持 `S00QA001`、未知码流内/带外保留与日志、未知码不输出 `providerCode`、带外已知 S00 码正确记录旧码。

### 2. 上游回归

```bat
uv run pytest tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**224 passed**。

### 3. 静态门禁

```bat
uv run ruff check --no-fix <5 个修改的 Python 文件>
uv run ruff format --check <5 个修改的 Python 文件>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：Ruff、Format、Ty 三平台、定制登记对账全部通过。

### 4. 修复后探针

```bat
uv run python -c "from chrys.service.aixcoding.gateway_status.codes import verdict_for, unified_code_of; print(verdict_for('S00QQ008', None)); print(verdict_for('S00QQ099', 429)); print(unified_code_of('INVALID_REQUEST'))"
```

结果：

```text
GatewayVerdict(status=400, kind=<ErrorKind.REQUEST_REJECTED: 'request_rejected'>, retryable=False, unified_code='S00QQ008', err_code='INVALID_REQUEST')
GatewayVerdict(status=429, kind=<ErrorKind.RATE_LIMITED: 'rate_limited'>, retryable=True, unified_code='S00QQ099', err_code='')
S00QA001
```

## 2026-12-10 重试规则增补

### 1. 定制行为测试

```bat
uv run pytest -n 0 aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_progress.py aixcoding/tests/llm/test_model_queue_cancel.py -m "not integration and not gc_calibration" -q
```

结果：**244 passed in 11.03s**。

覆盖：R 前缀统一不重试、其他 S00 统一重试、旧非 S00 行为不变、RA/RP 新码与 QA/QP 兼容别名、39 个已知码全表断言、流内/带外 carrier 一致性、真实 `APIStatusError` 全链路、严格 bool 守卫与异常吞没、ACP 排队 `errorCode`、TUI 排队重试卡一致性。

### 2. 上游回归与架构

```bat
uv run pytest -n 0 tests/foundation/errors tests/orchestration/invoker/test_wire_retry_policy_adapter.py tests/kernel/test_wire_retry.py -m "not integration and not gc_calibration" -q
uv run pytest -n 0 tests/architecture/test_layering.py -q
```

结果：上游回归 **806 passed in 17.08s**；分层守卫 **223 passed in 34.56s**。

### 3. 静态门禁

```bat
uv run ruff check <本次 12 个 Python 文件>
uv run ruff format --check <本次 12 个 Python 文件>
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
uv run ty check --error-on-warning --python-platform win32 src/chrys
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_docs.py
```

结果：Ruff、Format、Ty 三平台全部通过；定制登记对账 **215 rows / 295 markers / 0 warnings**；文档校验 **OK**。

### 4. 独立复审与 R2 修正

- 复审 AI：CodeBuddy `verifier`，只读独立审查。
- 技术行为：未发现 blocker；R 前缀、carrier、classify 钩子、QA/QP 别名、ACP/TUI 队列一致性均通过。
- 治理 blocker：`event_handlers.py` 相对上游基线实际为 **+46/−13**，已签 R2 清单为 **+37/−11**，且排队拒绝判定未写入 R2 描述。
- 处置：设计 R2 行已按实际快照修正为 **+46/−13**，补充“统一码优先的排队拒绝重试卡判定”；责任人已于确认意见⑦追认。
- 两个 minor 已补齐测试：非 bool/异常 carrier 不覆盖原判定；首轮 39 个已知码全表断言（最终权威码表补齐结果见下节）。

### 5. 统一验证入口（未通过，环境限制）

```bat
chcp 65001 >nul && set "PYTHONUTF8=1"&& uv run python aixcoding/tools/verify.py --smart --paths <本次改动文件>
```

结果：**未通过**。完整定制套件报告 **46 failed, 1640 passed, 73 skipped**；首个失败为
`aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py::test_install_ps1_online_channel_contract`，
与本次改动无关，且进程被既有 `[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED]` 日志中断，未进入上游 architecture 套件。
该结果不作为本批次通过证据；直接相关结果见本节第 1–3 项。

## 2026-12-10 最终增量复验

### 1. 权威码表与边界修复

- 补齐 `S00UP001–004` 与 `S00QB999` 的旧 errCode 映射；旧 `QB001–004/006/011` 保留为兼容别名。
- `S00UP006` 未进入固定码表，按权威 §3.5 不引入。
- 未知统一码在 TUI 排队拒绝中按前缀判定：未知非 R 保留重试卡，未知 R 清除重试卡；无 raw 时旧 legacy 行为不变。
- 测试独立枚举 **29 个权威/现存固定码 + 15 个兼容别名 = 44 个已知码**，并断言生产表集合完整。

### 2. 行为测试

```bat
uv run pytest -n 0 aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_progress.py aixcoding/tests/llm/test_model_queue_cancel.py -m "not integration and not gc_calibration" -q
uv run pytest -n 0 tests/foundation/errors tests/orchestration/invoker/test_wire_retry_policy_adapter.py tests/kernel/test_wire_retry.py -m "not integration and not gc_calibration" -q
uv run pytest -n 0 tests/architecture/test_layering.py -q
```

结果：相关定制套件 **267 passed in 21.62s**；上游回归 **806 passed**；分层守卫 **223 passed**。

新增端到端锚点：真实 `ExchangeRecorder.failed()` 驱动带外 carrier 挂载，并断言 `classify_error → failure_facts → failure_fields`；另补 `raw=None` 时未知统一码首参边界。

### 3. 静态与文档门禁

- Ruff / Format：通过。
- Ty：Linux / macOS / Windows 三平台通过。
- `gen_customizations.py --strict`：**215 rows / 295 markers / 0 warnings**。
- `check_docs.py --closure`：**OK**。
- 修正文档陈旧项：UN504 后缀说明、双表事实来源、TUI 未知码注释、失效测试路径、历史 minor 状态与最终记录引用。

### 4. 独立复审结论

- `verifier` 最终增量复审：**0 blocker，有条件通过**；剩余为文档/测试追踪 minor。
- 上述 minor 已在本轮修复：补 `ExchangeRecorder.failed` 端到端测试、统一码表/TUI 注释、清理 stale pending 与失效前向引用。
- 完整 Smart Test 仍受既有 `internal_installer` 与 safe-delete 环境问题阻断，未作为通过证据。

## 2026-12-11 分支摘取复验（feat/llm-status-code-retry）

摘取分支基于 `main_aixcoding_cli`（`24afbf7f`），12 个提交按拓扑序自 `llm-status-code`（`a627d513`）
cherry-pick（`-x` 记录来源），剔除 CSAS 请求头与 skills 放宽两类无关内容；本复验在独立 worktree
`D:\project\iCode-statuscode-retry` 完成，HEAD `a36378d2`（含摘取状态与管线文档提交）；R2 审批对账与
完整架构套件两项于 `b46942d3` 补跑（其间仅有文档提交，代码未变）。

### 1. 静态门禁（8/8 通过）

- `ruff check src/ tests/ aixcoding/tests/`：通过。
- `ruff format --check`（同范围）：3095 files already formatted。
- `ty check --error-on-warning`：linux / darwin / win32 三平台均 0 error / 0 warning。
- `gen_customizations.py --strict`：**check OK — 159 registration row(s) / 239 marker(s) across 28 design(s), 27 retired id(s), 0 warning(s)**（行数较 2026-12-10 减少：随迁剔除的 CSAS/skills v6 登记不在本分支）。
- `check_docs.py --closure`：**OK**（36 ADR / 60 design / 59 self-review）。
- `check_r2_diff.py --base main_aixcoding_cli`：**OK**（本分支触碰的上游文件全部在已批准范围内）。

### 2. 行为测试

- 定制错误码/重试套件：`uv run pytest aixcoding/tests/llm aixcoding/tests/tui -m "not integration and not gc_calibration"` → **308 passed**。
- 上游受影响面：`tests/app/tui/screens/main/test_error_display.py`、`tests/app/tui/screens/test_model_config_test_button.py`、`tests/orchestration/engine/test_rollback_swap.py`、`tests/foundation/i18n` → **417 passed, 4 skipped**。
- 分层守卫 `tests/architecture/test_layering.py`：**223 passed**（与 2026-12-10 基线一致）。
- 等待清单守卫 `tests/architecture/test_trajectory_wait_inventory.py`：**57 passed**（manifest 随 `queue_code` 改名同步，无 reopened wait）。
- 登记守卫 `aixcoding/tests/tools/test_gen_customizations.py`：**40 passed**。
- Smart Test（`--smart --paths`，29 个改动路径）：**23499 passed / 26 failed**。26 个失败全部位于改动面之外（importer 关联选中）：1 例（rg 嵌套 glob 语法）系新 worktree 缺 vendored ripgrep，补装 `rg.exe` 后复绿；其余 25 例为同机既有环境限制——Windows 长路径（WinError 206）21 例、长文件名 owner-only 文件（Errno 3）2 例、长 cwd fallback 1 例、workflow worker 字节码私有缓存为空 1 例；**同一组用例在基线树（`feat/llm-csas-client-headers`，不含本分支改动）同机复现 25 failed / 7 passed，失败用例清单逐例一致**，与本分支零关联。完整 `tests/architecture` 套件因上述环境失败未由 Smart Test 续跑，改为单独直跑（见下一条）。
- 完整架构套件 `uv run pytest tests/architecture -m "not integration and not gc_calibration"`：**1336 passed, 7 failed, 3 skipped**。7 个失败全部是 `test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait` 的 Windows 路径分隔符断言（期望 `tests/test_bad\.py`，实报 `tests\test_bad.py`）；**基线树同机同样 7 failed**，与本分支无关。

### 3. i18n

- `scripts/i18n.py extract → update → check`：全部通过（exit 0）；POT/PO 与随迁版本内容零漂移（第二次运行仅产生 autocrlf 行尾幻影，已还原，无内容变化）。

### 4. 只读审计（独立 Verifier，8 项全部 PASS）

- 42 文件白名单精确吻合（29 源码/测试/资源 + 12 批次文档 + 1 新增管线文档）。
- 14 个无关关键词零残留（`internal_installer` ×4 为随迁存量环境描述，与源分支逐字一致）。
- `csas` 词逐行裁决：仅剩响应头读码链路 `x-csas-status-code`（含容错拼写），零请求头注入内容。
- 无新增测试豁免：quarantine / skip / xfail / closure-exemptions 零命中。
- 签认字段完整性（R10）：四份 design/self-review 的签认内容与源分支逐字一致，本分支零额外改动。
- 对源分支总差异面全部落在既定允许项：16 个 OUT 文件逆向差异（与 `main_aixcoding_cli` 逐字节一致）+ v2 三文档 CSAS 段删除 + 摘取状态块 + `error-pipeline.md` 新增。
- marker↔登记一致性：4 处 gateway status v2 测试 marker 与 design 登记表逐一对账（skills 无新增 marker）。
- `error-pipeline.md` 七节口径与实现一致（§4.5.1 逐码表 44 行与 `codes.py::_unified_retryable` 零偏差）。
- 结论：**0 blocker / 0 minor，通过**。

环境记账（新增，与本批无关，供后续批次知悉）：本机 Windows 长路径/长文件名限制导致
`tests/service/tools/test_search_paths.py`（21 例）、`tests/service/tools/test_search_explicit_paths.py`
（1 例）、`tests/service/workflows/test_store.py`（1 例）、`tests/service/state/test_fork_session.py`
（1 例）确定性失败；`tests/orchestration/workflows/test_package_trust.py`（1 例）字节码私有缓存为空
——均经基线树同机复现确认，失败用例清单与本分支逐例一致。另有
`tests/architecture/test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait`
（7 例）在 Windows 因路径分隔符恒红，同样经基线树复现。另：新 worktree 初始化需运行
`scripts/fetch_rg.sh` 补 vendored ripgrep，否则 rg 语法类用例以 PATH 旧版兜底而红。

## 2026-12-11 上游改动收敛复验（评审 major-5 部分整改）

按责任人裁决，本轮只做两项且不改任何重试语义：删除 `event_handlers.py::on_error` 中
`session_fork_failed` / `session_clear_failed` 两处恒为 no-op 的追码追加；把追码规则移入定制包
`gateway_status/tui_copy.py::append_unified_code`（上游 `_render_display_with_hint` 只留一行调用）。
`tests/orchestration/engine/test_rollback_swap.py` 夹具随之恢复原状，该文件与主干逐字一致、
退出本批上游改动集。

### 1. 差异面

- `event_handlers.py` 对主干：**+37/−16（13 hunk）**，整改前为 +53/−18（15 hunk）。
- `test_rollback_swap.py`：`git diff main_aixcoding_cli` 为空（退出 R2 表）。
- 新增定制文件 `src/chrys/service/aixcoding/gateway_status/tui_copy.py`（无 marker，无需登记）。
- 行为逐字不变：`append_unified_code` 是原静态方法的原样搬迁，删除的两处调用本就拿到 `facts=None`。

### 2. 门禁与测试

```text
uv run ruff check / ruff format --check（变更文件与 gateway_status/）→ 全绿
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys → 三平台全绿
uv run pytest aixcoding/tests/llm aixcoding/tests/tui → 308 passed
uv run pytest tests/app/tui/screens/main/test_error_display.py \
  aixcoding/tests/tui/test_queue_status_retry_card_chain.py \
  tests/orchestration/engine/test_rollback_swap.py → 103 passed, 2 skipped
uv run pytest tests/architecture/test_layering.py -n0 → 223 passed
uv run python aixcoding/tools/gen_customizations.py --strict
  → check OK — 158 registration row(s) / 238 marker(s) / 0 warning
uv run python aixcoding/tools/check_docs.py --closure → OK
```

登记与 marker 各减 1（删除 `test-rollback-renderer-code` 及其 marker），对账通过。

### 3. 未处理项（按责任人指令）

评审的 blocker-1/2/3、major-1～4 本轮不修改（涉及重试语义、展示口径与带外挂点，需单独裁决）；
major-5 的 marker 归属提示与 design §五 R1 对照表本轮未补。design 的 R2 行数与登记表已按实际更新，
**需责任人重签**（R10）。

## 2026-12-11 第二轮评审整改复验

按责任人 2026-12-11 的裁决：blocker-2 与 major-1 修复、major-5 补齐 marker 与 R1 表；
blocker-1 记为已知风险、blocker-3 记为非目标；major-2/3/4 待裁决（design §十一）。

### 1. 改动

- **blocker-2**：`foundation/errors/display.py::_provider_text` 在截断前把文案折叠为单行
  （单行面上的换行会被 sanitizer 换成 U+FFFD，并让终态卡的"已展示"比较失效）；
  `event_handlers.py::on_error` 的去重改为两侧空白归一化后比较。
  新增锚点：`aixcoding/tests/llm/test_gateway_display_v2.py::test_multiline_provider_text_folds_to_one_line`、
  `tests/app/tui/screens/main/test_error_display.py::test_a_wrapped_provider_text_is_not_repeated_as_the_raw_line`。
- **major-1**：`gateway_status/codes.py` 增 `_TERMINAL_UNIFIED_CODES = {"S00QB007", "S00QQ004"}`
  （用户主动停止/取消），`_unified_retryable` 先判例外；码表两行与 `test_retryable_prefix_policy`
  的参数同步为 `False`。
- **major-5**：`event_handlers.py` 的 7 处 `facts` 透传各补同一 marker，登记点
  `tui-error-shows-unified-code` 计数 1→7；design §五 补 R1 逐行归属表。

### 2. 门禁与测试

```text
uv run ruff check src/ tests/ aixcoding/tests/ → All checks passed
uv run ruff format --check（同范围）→ 3096 files already formatted
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys → 三平台全绿
uv run pytest aixcoding/tests/llm aixcoding/tests/tui → 311 passed
uv run pytest tests/app/tui/screens/main/test_error_display.py \
  tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n \
  tests/orchestration/engine/test_rollback_swap.py → 418 passed, 4 skipped
uv run pytest tests/architecture/test_layering.py -n0 → 223 passed
uv run python aixcoding/tools/gen_customizations.py --strict
  → check OK — 158 registration row(s) / 244 marker(s) / 0 warning
uv run python aixcoding/tools/check_docs.py --closure → OK
```

### 3. 差异面

- `event_handlers.py` 对主干：**+44/−15（`-U0` 16 hunk）**；`display.py` +63；
  `test_error_display.py` +80/−2；`test_rollback_swap.py` 与主干一致（不在改动集）。
- hunk 口径统一为 `git diff -U0`；默认 `-U3` 会把相邻块合并，两种数字不可混用。

### 4. 未处理项

major-2/3/4 已在第三轮整改（见下节）。design 的 R2 行数、登记计数与正文（§A 终态例外、
§B 码形状、§C 契约特征、§五 R1 表、§十一 裁决记录）已更新，**需责任人重签**（R10）。

## 2026-12-11 第三轮整改复验（major-2/3/4）

- **major-2**：`codes.py` 新增 `is_unified_code_shape`（固定族 `S00[A-Z]{2}\d{3}`；
  `S00UM…` 非空字母数字后缀；`S00UN…` 三位数字后缀），并在 `is_gateway_code` /
  `is_unknown_unified_code` / `unified_code_of` / `verdict_for` / `translate` / `attach` /
  `outband.header_code` / `retryable_rejection` 统一使用；畸形串不挂载体、不改写判定。
  新增参数化用例 `test_malformed_code_never_reads_as_a_gateway_failure`（7 种畸形串）。
- **major-3**：`attach.py::_body_code` 对 body 旧名增加网关契约特征门槛（顶层数值 `code` 在
  HTTP 区间，或 `error.traceId` 存在）；新增 `test_non_gateway_body_code_does_not_steer_the_verdict`。
- **major-4**：`tests/app/tui/screens/test_model_config_test_button.py` 恢复 RATE_LIMITED +
  服务端原话用例（断言原话展示、模板不出现、原文随后），保留 CONTEXT_OVERFLOW 的模板让位用例。

门禁与测试：

```text
uv run ruff check src/ tests/ aixcoding/tests/ → All checks passed
uv run ruff format --check（同范围）→ 全绿
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys → 三平台全绿
uv run pytest aixcoding/tests/llm aixcoding/tests/tui → 319 passed
uv run pytest tests/app/tui/screens/main/test_error_display.py \
  tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n \
  tests/orchestration/engine/test_rollback_swap.py → 419 passed, 4 skipped
uv run pytest tests/architecture/test_layering.py -n0 → 223 passed
uv run python aixcoding/tools/gen_customizations.py --strict → 158 行 / 244 marker / 0 warning
uv run python aixcoding/tools/check_docs.py --closure → OK
```

## 2026-12-15 包装异常链补全（feat/errorcode_repair，接 `05121b96`）

> 范围：把 `05121b96`（带外载体沿显式异常链挂载）同源的读取缺陷补齐到**流内识别**与**排队帧字段读取**两条路径。
> 需求与验收见 `requirements.md` §8；方案见 `design.md` §十二（已签认，确认意见⑩ / ⑪）；用例见 `test-plan.md` T23–T33；
> 管线现状见 `llm-status-code-adaptation/error-pipeline.md` §八。改动全部落在定制目录，**零上游接触面**。
> 现状边界（独立复审 major-2）：当前生产接线下守卫与 `translate` 收到的是**裸 SDK 异常**，
> 流内与排队两处属**防御性同源补全**，是否保留待责任人裁决（R5）。

### 1. 改动面（最终快照）

| 文件 | 改动 |
|---|---|
| `src/chrys/service/aixcoding/gateway_status/translate.py` | 新增公开 `gateway_node(exc)`：沿 `iter_explicit_graph` 取第一个"body 命名了网关码"的节点；`_body_attr` 逐节点吞属性异常；整条链无法遍历时返回 `None`；`_gateway_body` 改为读该节点 |
| `src/chrys/service/aixcoding/gateway_status/__init__.py` | 导出 `gateway_node` |
| `src/chrys/service/aixcoding/llm_queue/queue_frames.py` | 新增 `_reading_node(exc)`（`gateway_node` 命中则读该节点，否则读 `exc` 本身）与 `_field(exc, name, accept)`；`_string_field` / `_body_dict` / `_trace_id` / `_exception_summary` 改用，不再自行遍历链 |
| `aixcoding/tests/llm/test_gateway_status_v2.py` | 新增 T24、T27、T32 |
| `aixcoding/tests/llm/test_model_queue_frames.py` | 新增 T25、T26、T28、T29、T30、T31 |

git stat（提交 `990bdf56` 实际）：**12 files changed, 616 insertions(+), 18 deletions(-)**
（代码 3 文件 + 测试 2 文件 + 文档 7 份；T33 与签认记录在其后的未提交改动中）。

### 2. 行为测试（已执行）

```bat
uv run pytest aixcoding/tests/llm -q -n0 -p no:cacheprovider
```

结果：**295 passed in 5.79s**（286 例基线 + 本轮新增 9 例；既有 v1 / v2 网关用例与排队帧用例全绿）。

### 3. 静态门禁（已执行）

```bat
uv run ruff check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_model_queue_frames.py
uv run ruff format --check <同上范围>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py
uv run python aixcoding/tools/check_docs.py
```

结果：Ruff **All checks passed**；Format **10 files already formatted**（首轮曾报 `S112` 与格式差异，已改为
`value = None` / `_body_attr` 兜底并 `ruff format` 后复绿）；ty **三平台（win32 / linux / darwin）
All checks passed**；文档校验 **OK**（37 ADR / 61 design / 60 self-review）。

### 4. 未通过 / 未执行项（如实记录，不作为通过证据）

1. **上游 Smart Test**：`uv run python scripts/chrys_test.py --smart --paths <改动路径>`
   选中 18 target / 12615 用例；末段出现失败且进程被既有
   `[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED]` 日志打断，**未产出 Summary**。
   本机既有环境失败（Windows 长路径 / 缺 `pwsh` / vendored ripgrep 缺失 / safe-delete 钩子）已在
   2026-12-10、2026-12-11 各节记录，本轮未取得失败清单，不作为通过证据。
2. **定制全量套件**：`uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -n0 -q`
   进度行显示约 40 余例失败（16% / 40–44% / 80% / 88% 区段），随后同样被 safe-delete 钩子打断、
   **未输出失败清单**；失败面位于 `aixcoding/tests/llm` 之外，与本轮改动无 import 关联。
   直接相关证据以第 2 项 `aixcoding/tests/llm` **295 passed** 为准。
3. **定制点登记对账**：`uv run python aixcoding/tools/gen_customizations.py --strict`
   **FAILED（72 error / 0 warning）**；已逐行复核，72 个 error 全部指向工作区未跟踪的
   `.workbuddy/pt-merged/**` 测试夹具目录，**已跟踪树内 0 error**（本轮不新增 marker、不新增登记行）。
   仍需在干净工作区复跑以留正式证据。
4. **未执行**：`design.md` §十二 签认（R10，顶部四栏由责任人本人填写）、独立 reviewer 第二轮复审、
   提交与推送（按 §4.2 逐条授权）。

### 5. 独立复审（首轮）与整改

首轮独立复审由 CodeBuddy `verifier` 只读执行：**无 blocker**，2 major / 8 minor。处置：

| 项 | 结论 | 处置 |
|---|---|---|
| major-1：`translate` 与 `queue_frames` 选节点口径分叉（多节点链上 `raw` / `trace_id` / `reject_message` 可能取外层非网关 body） | 已整改 | 节点选择集中到 `gateway_node`，排队帧读**同一节点**（未命中则读顶层）；新增 T29 |
| major-2：问题陈述与现网接线不符（守卫实际收到裸 SDK 异常） | 已修订文档 | `requirements.md` §8、`design.md` §12.1、`error-pipeline.md` §八 改为"防御性同源补全 + 触发条件"；是否保留待责任人裁决 |
| minor-1：`translate` 无逐节点属性兜底 | 已整改 | `_body_attr` 逐节点吞异常；新增 T30 |
| minor-2：遍历异常逃逸会顶替原始失败 | 已整改 | 整链 `try` → `gateway_node` 返回 `None`，守卫原样抛出原异常；新增 T31 |
| minor-3：早期停止（节点自带 HTTP 状态不下钻）未被钉住 | 已记录 + 钉住 | 新增 T32；`design.md` §12.6 与 `error-pipeline.md` §8.2 记为已知边界 |
| minor-4：`_exception_summary` 混合来源 | 已注明 | `error-pipeline.md` §8.2 写明仅影响 detail 卷 |
| minor-5：`_code_of` 对 `err_code` 接受任意非空串，链扫描扩大可达面 | 既有规则，未新增 | 记入 §8.2；是否补门槛用例待责任人裁决 |
| minor-6："未包装零变化"的边界 | 已写明（PR #183 finding-2 再校准） | `requirements.md` §8.1.2 / §8.2.3：链上无网关节点时读顶层，与改动前一致；唯一收紧是 `_exception_summary` 的 `status_code` 只接受非 bool 整数 |
| minor-7：文档统计与引用过期（137+/16-、289 passed、T 区间、`attach` 参数顺序、§8.2.3 映射） | 已更正 | 本节与相关文档已按最终快照更新 |
| minor-8：工作区未跟踪文件（`mock_gateway.py`、`NUL`、`.workbuddy/`、`.codebuddy/`、`aixcoding/docs/pr/`、两份草稿） | 未入提交；工作区未清理 | 至 `95e064b6` 的 4 个提交 diff 均无混入（显式暂存路径）；文件仍在工作区，后续提交继续只暂存显式路径 |

### 6. 提交、推送与签认后复验（2026-12-15）

- 提交：`990bdf56` `fix(gateway-status): read gateway fields through wrapped SDK exceptions`
  （12 files changed, 616 insertions(+), 18 deletions(-)；仅显式暂存已跟踪文件，未跟踪文件未入库）
- 推送：`05121b96..990bdf56  feat/errorcode_repair -> feat/errorcode_repair`
- 签认：责任人于 2026-12-15 确认 `design.md` §十二（确认意见⑩）。`model-queue-client/design.md` 的确认日期
  曾同步改为 2026-12-15，后经第二轮复审（R2-3）由责任人恢复为 2026-12-04，该文件无改动。
- **治理偏差**：签认发生在提交与推送**之后**，与 R10"签认前不动代码"的顺序要求相反，已在 `plan.md` 与
  `self-review.md` 如实记录；后续批次须先签认再提交。
- 签认后复验（全部已执行）：

```bat
uv run pytest aixcoding/tests/llm -q -n0 -p no:cacheprovider
uv run ruff check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py aixcoding/tests/llm
uv run ruff format --check <同上范围>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：**295 passed in 7.04s**；Ruff **All checks passed**；Format **17 files already formatted**；
ty **三平台 All checks passed**；`check_docs.py` **OK**（37 ADR / 61 design / 60 self-review）；
`gen_customizations --strict` 仍 FAILED（72 ERROR），逐行复核**全部**来自未跟踪 `.workbuddy/pt-merged/**`
夹具，非 `.workbuddy` 的 ERROR 数为 **0**。

- 仍未闭环：确认意见⑩ 中 major-2 / minor-5 两项裁决占位符未填；独立 reviewer 第二轮复审未做；
  干净工作区复跑对账未做；未跟踪文件待清理；Smart Test 与定制全量套件仍被 safe-delete 钩子打断，无失败清单。

### 7. T33 实施与复验（确认意见⑪ 签认后，2026-12-15）

- 责任人已把两项裁决写入确认意见⑩（major-2 = 保留；minor-5 = 补门槛用例）并追加确认意见⑪ 签认 T33 增补。
- 实施（纯测试增量，零生产代码改动）：
  `aixcoding/tests/llm/test_gateway_status_v2.py::test_wrapped_inner_legacy_err_code_is_still_a_gateway_failure`
  ——外层非网关 body + `__cause__` 内层 `{"err_code": "WHATEVER_UNKNOWN", "code": 502, …}`，
  断言包装与未包装同 body 的 `code` / `kind` / `retryable` / carrier 五字段逐字段一致（仅锚定现状，不放宽也不收紧）。
- 复验（全部已执行）：

```bat
uv run pytest aixcoding/tests/llm -q -n0 -p no:cacheprovider
uv run ruff check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py aixcoding/tests/llm
uv run ruff format --check <同上范围>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py
uv run python aixcoding/tools/check_docs.py
```

结果：**296 passed in 6.52s**（T33 新增 1 例）；Ruff **All checks passed**；Format **17 files already formatted**；
ty **三平台 All checks passed**；`check_docs.py` **OK**（37 ADR / 61 design / 60 self-review）。
- 本节改动**尚未提交**（含签认记录、T33 测试与文档同步）；提交需逐条授权。

### 8. 第二轮独立复审（切换模型后的主会话，只读，2026-12-15）

- 结论：**代码 0 blocker / 0 major**；文档 minor 2 项已修订、治理观察 1 项待责任人处理（详见 `self-review.md`）。
- 独立复跑：`uv run pytest aixcoding/tests/llm -q -n0 -p no:cacheprovider` → **296 passed in 6.66s**。
- 只读探针：循环显式链终止并仍选中网关节点；多节点链 `_reading_node` 指向内层网关节点；码表外 `err_code`
  + 502 的 body 被识别为 `server_error` / 可重试（T33 钉住）；无网关节点时读异常本身；仅 `args[1]` 链可选到内层。
- 修订：R2-1（`design.md` §12.2 / `error-pipeline.md` §8.1 / `self-review.md`："三处同源"改为"流内识别与排队帧
  共用 `gateway_node`，`attach` 保持既有口径"）；R2-2（本节"草案待签认 / 538 insertions"与 `requirements.md` §8
  标题过期，已更正）。

### 9. PR #183 独立评审裁决与处置（2026-12-15）

- 裁决：**Approve**，代码 0 blocker / 0 major；硬标准全通过（上游接触面 0、`check_r2_diff` OK、
  T1–T4 复核无更优方案、证据全部复跑一致）。
- 评审人在干净工作区补得本会话一直缺失的证据：`gen_customizations.py --strict` → **OK**
  （161 行 / 248 marker / 0 error / 0 warning）；`tests/architecture -k "layer or tier"` → 228 passed。
  据此 `plan.md` 两项待办已勾选。
- 合并前 minor：
  1. **minor-A**：PR #183 描述当时停留在第一个提交（只有 `attach.py` + 135 passed）。现状（2026-12-15 经
     GitHub API 核对）：描述已更新为三提交版（`05121b96` / `990bdf56` / `edb196d4`，含 `translate.py` /
     `queue_frames.py` 改动、T24–T33、major-2"防御性同源补全"定性、296 passed）。本条原写"本节给出可直接粘贴的
     完整描述文本"与事实不符，已更正（见第 10 节）；评审闭环提交（`95e064b6` 及其后）的补列属 PR 侧动作，
     由责任人处理，不在仓库留痕。
  2. **minor-B**：`plan.md` 清理未跟踪文件、干净工作区对账两项已勾选；"裁决待办处理方案"一节的
     粘贴文本已删除、状态改为"已裁决并闭环"。
- 候选 finding（均不阻断，已留档/修订）：
  1. **finding-1**（`gateway_node` 只认 body 码，contract B 仅响应头带码且被包装时 `_reading_node` 回落顶层、
     三个字段全 `None`）：已作为"选择盲区（当前生产接线不可达）"写入 `design.md` §12.6 与
     `error-pipeline.md` §8.2；备选修复（回落到第一个带 body 的显式节点）未采纳。
  2. **finding-2**（"逐字一致"过宽：`_exception_summary.status_code` 由原样透传收紧为非 bool 整数）：
     `requirements.md` §8 引言、`design.md` §12.2、`queue_frames.py::_reading_node` docstring 与本节
     minor-6 行均已校准。
  3. **finding-3**（响应头与 body 码冲突时 `attach` 头优先、`translate` body 优先，carrier 可不同）：
     作为既有行为写入 `error-pipeline.md` §8.2，本批次不修。
  4. **finding-4**（`terminal_queue_rejection` 独立路径在包装下改动前后都读不到）：`test-plan.md` 覆盖矩阵
     后加注，仅记录。
- 治理观察：R10 顺序偏差（先提交后签认）已由三份文档如实记录，评审裁决不阻断。

### 10. PR #183 第二轮独立评审裁决与处置（2026-12-15）

- 裁决：**维持 Approve**（HEAD `95e064b6`）；增量提交为纯文档 + 1 处 docstring，无逻辑变更，门禁复跑一致。
- 合并前 minor 与候选 finding 的处置：

| 项 | 处置 |
|---|---|
| minor-C（`test-plan.md` 覆盖映射被 blockquote 截断，T33 行脱表） | T33 行并回表内；finding-4 注记移到表后 |
| minor-D（minor-8 行与 `plan.md` 状态不同步） | 第 5 节该行与 `plan.md` 待办统一为"未入提交；工作区未清理" |
| minor-A（PR 描述 / 本文件第 9 节自述） | 第 9 节按 GitHub 现状更正；评审闭环提交的补列属 PR 侧动作，不在仓库留痕 |
| finding-2 残留（`error-pipeline.md` §8.1 末条"逐字一致"） | 按 `design.md` §12.2 同口径校准 |
| 同类补查（二审未列） | `error-pipeline.md` §八 用例引用 T23–T32 更正为 T23–T33 |

- 核对：二审 minor-A 称"PR 描述仍是旧版"，与 GitHub 现状不符。经 GitHub API 核对（2026-12-15 11:59Z），
  描述已是三提交版（`05121b96` / `990bdf56` / `edb196d4`，296 passed）；PR `updated_at`（11:51:35Z）
  与二审提交时刻相同，此后未再变更。描述"改动"节未列 `95e064b6` 及其后的评审闭环提交。
- 本轮仅改文档（4 个文件），未重跑测试。
- 复验（文档改动后）：

```bat
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
```

结果：`check_docs.py` **OK**、`--closure` **OK**（37 ADR / 61 design / 60 self-review），与改动前基线一致；
`git diff --check` 无告警。`test-plan.md` 覆盖映射经 markdown-it 复析：表格 13 行完整（末行为 T33），
finding-4 注记为独立 blockquote。

## 2026-12-16：流式建流失败追码（design §十三，已签认：确认意见⑫）

现场：内网 v0.38.0-dev-7e224b1，流式请求 `stream:true`（profile `qwen_chat_long`）建流阶段 HTTP 401，
响应头 `x-csas-status-code: S00RA003`，body contract B；TUI 无 `(S00RA003)`。CD run `49548900355`
commit `7e224b18` 已确认含全部既有修复，排除版本缺口。

改动（worktree）：`src/chrys/service/llm/observer.py` `attach_stream` 全流挂 cleanup hook（+4/−6），
`_close_dropped_stream` abandon 分支保留 owned 守卫；`aixcoding/tests/llm/test_gateway_status_v2.py` 新增 T34/T35/T36/T37 四条；
`design.md` §十三 + R2 清单 + 2 条定制点登记；requirements §9 / test-plan T34-T37 / plan 增补节。

```
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q -k "stream_open_http_401 or dropped_stream_cleanup or stream_failure_owned or stream_failure_retryable"
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q
uv run pytest aixcoding/tests/llm -n0 -q -m "not integration and not gc_calibration"
uv run pytest tests/service/llm/test_observer.py -n0 -q -m "not integration and not gc_calibration"
uv run ruff check src/chrys/service/llm/observer.py aixcoding/tests/llm/test_gateway_status_v2.py
uv run ruff format --check src/chrys/service/llm/observer.py aixcoding/tests/llm/test_gateway_status_v2.py
uv run python aixcoding/tools/gen_customizations.py
uv run python aixcoding/tools/check_docs.py
```

结果（逐条）：新增 4 例 **4 passed**；网关文件 **143 passed**；定制 llm 全量 **300 passed**；
上游 observer **13 passed**（该 13 例仅覆盖 `intermediate_text_signal`，**不作为 stream 所有权证据**；
所有权语义由新增 T35/T36/T37 与独立审查确立）；ruff check **All checks passed**、format **2 files already formatted**；
`gen_customizations.py` 跟踪树内（`ERROR src/chrys` / `ERROR aixcoding`）**0 error**（新增两 marker 均已登记，
其余为既有 `.workbuddy/pt-merged/**` 噪音）；`check_docs.py` **OK**。

独立端到端复现（截图响应原样，非测试）确认：流式失败经 cleanup hook → `failed()` → `attach_outband_failure`
后，`failure_facts().unified_code == "S00RA003"`，TUI 追码文本正确追加 `(S00RA003)`（脚本实跑输出
`ident auth failed(S00RA003)`）。

未验证：真实网关 live E2E（沿用批次既有风险）；`--full` 全量未跑（本次为单点增补，采用 Smart Test 等价的定向全量
llm + 上游 observer）。签认：design §十三 已由责任人本人在确认意见⑫签认（R10）。

## 2026-12-16 整改复验（Request changes：B-1 / B-2）

评审给出 Request changes（方案与实现通过、2 项合并前必处置）。责任人签认 design ⑫（选择 B-2(a) 接受副作用）后，
作者侧完成落盘并复验如下：

```
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q
uv run pytest aixcoding/tests/llm -n0 -q -m "not integration and not gc_calibration"
uv run ruff check src/chrys/service/llm/observer.py aixcoding/tests/llm/test_gateway_status_v2.py
uv run ruff format --check src/chrys/service/llm/observer.py aixcoding/tests/llm/test_gateway_status_v2.py
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
git diff --check 94ccff9d..<head>
```

结果（逐条，Windows / 本次实际执行）：T38 等流式定向 6 例 **6 passed**；网关文件 **145 passed**；
定制 llm 全量 **302 passed**；ruff check **All checks passed**、format **1 file already formatted**；
`check_docs.py` 与 `--closure` 均 **OK**（37 ADR / 61 design / 60 self-review）；`git diff --check` 无告警。

落盘清单：design §13.9 副作用与接受记录 + §五逐行归属 §十三行 + §六三条隐式假设；requirements §9.2.3/§9.3 改为事实；
test-plan 补 T34–T38；self-review 追加整改复审节。未改上游代码（observer.py 仍为 a6aac695 的 +4/−6）。

## 2026-12-16 方案切换复验（§十三 方案 X：wire_client 单点挂载）

责任人裁决把 §十三 实现由 observer.py（⑫ 所签，未合并）切换为方案 X，本节记录切换后的验证。
改动（worktree）：`src/chrys/service/llm/observer.py` 回退至与 `main_aixcoding_cli` 逐字一致
（`git diff main_aixcoding_cli -- <file>` 为空）；`src/chrys/service/llm/wire_client.py` +9/−1（流出口接线，
单 marker）；定制包 `attach.py` +41/−5（新增 `install_stream_failure_hook` + docstring 扩展；含评审整改：
安装失败降级记 detail debug）、`__init__.py` +2/−1（导出）；测试文件改写（旧 seam 测试 5 条替换为
T34–T41 八条）；design/test-plan/requirements/plan/error-pipeline 同步改写。

```
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q -k "stream"
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q -m "not integration and not gc_calibration"
uv run pytest tests/service/llm/test_wire_client.py tests/service/llm/test_observer.py -n0 -q -m "not integration and not gc_calibration"
uv run pytest aixcoding/tests/llm -n8 -q -m "not integration and not gc_calibration"
uv run ruff check src/chrys/service/llm/wire_client.py src/chrys/service/llm/observer.py src/chrys/service/aixcoding/gateway_status/attach.py src/chrys/service/aixcoding/gateway_status/__init__.py aixcoding/tests/llm/test_gateway_status_v2.py
uv run ruff format --check <同上 5 文件>
uv run ty check --error-on-warning --python-platform win32 src/chrys   # linux / darwin 同
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/verify.py --smart --paths <5 个改动路径>
```

结果（逐条，Windows / 本次实际执行）：流式定向 **20 passed**；网关文件 **148 passed**；
上游 `test_wire_client.py` + `test_observer.py` **48 passed**（接线文件的上游镜像回归）；
定制 llm 全量 **305 passed**；ruff check **All checks passed**（1 处导入序自动修复后复检干净）、
format 全部 **already formatted**；ty **win32 / linux / darwin 全部 All checks passed**；
`gen_customizations.py --strict` 跟踪树内（src / aixcoding / tests）**0 error**（72 条 ERROR 全部位于
未跟踪的 `.workbuddy/pt-merged/**` 测试夹具噪音，与前两轮基线一致；新 marker
`stream-outband-carrier-attach` 落点 wire_client.py 已登记，observer.py 两行旧登记随回退撤销后无孤儿）；
`check_docs.py` 与 `--closure` 均 **OK**（37 ADR / 61 design / 60 self-review）。

统一入口全量（`uv run python aixcoding/tools/verify.py --smart --paths <5 个改动路径>`，本机）：上游
**12,536 passed / 25 failed**——25 例全部为同一测试
`tests/service/tools/test_search_paths.py::test_windows_long_search_roots_preserve_globs_and_avoid_long_cwd`
的参数化变体（Windows 长路径环境问题）；定制全量 **1,705 passed / 49 failed**，失败集中于三个既有环境文件：
`packaging/test_macos_pkg.py`（22，macOS 专用）、`internal_installer/test_install_internal_mirror_scripts.py`
（21，即 2026-12-10 节记录的首个失败文件，本机缺 `pwsh`）、`telemetry/test_binary_cd.py`（6）。

**失败归属甄别（与本改动无关的证据）**：① 四个失败文件对本改动触及的模块（`service.llm.*` /
`gateway_status`）**零导入边**（grep 核实）；② 直接相关的套件全绿——`aixcoding/tests/llm`（148 / 305）、
上游 `tests/service/llm` 镜像（48），失败清单中无任何 llm 用例；③ 同签名失败在 2026-12-10 / 12-11 /
12-15 各节已有记录（Windows 长路径 / 缺 `pwsh` / vendored ripgrep / safe-delete）。结论：延续批次既有
口径——本机全量失败不作为本批次证据，以直接相关的定向全绿为准；上游全量 12,536 passed 亦表明上游
回归面整体无恙。

未验证：真实网关 live E2E（沿用批次既有风险）。签认状态：§十三 方案切换已由责任人确认意见⑬签认（R10），
正文引用已随之修正。

## 2026-12-16 CI 红修复补档（commit 7cee66f0；PR #186 第 3 轮评审 M1 整改）

PR #186 第 3 轮 peer review（Approve）指出：第 2 轮整改（69bc607f）推送后 CI 在 Ubuntu 变红，其修复提交
7cee66f0 未随批次文档留痕（M1，major·合并前处置）。本节按 PR #154 先例补记；处置为评审三选项中的选项 1
（补档追认，不拆 PR、不免记录），由责任人 2026-12-16「按评审修正」指令授权。

- **CI 红证据**（本节撰写时经 GitHub API 与 job 日志核对）：`AIxCoding Tests` run 444（id 49767859220，
  head 69bc607f，2026-12-16T09:48Z 开跑）的 job「Custom tests (ubuntu-latest)」（id 153319170210）
  failure；**唯一**测试失败为
  `aixcoding/tests/llm/test_model_queue_cancel.py::test_cancelled_task_while_queued_sends_cancel`
  —— `test_model_queue_cancel.py:597` `assert len(cancels) == 1` → **`assert 0 == 1`**
  （job 日志 471 / 5269 行；worker `[gw5] linux -- Python 3.14.10`，满载 xdist），job 汇总
  `1 failed, 1822 passed, 49 skipped in 40.51s`；同 run 的 Windows job success（未踩中，非不存在）。
- **根因**：该测试以固定 `await asyncio.sleep(0.5)` 赌「队列帧已被吸收」再 `task.cancel()`，而生产侧
  `cancel_on_close` 只在流关闭那一刻判定一次 `queued`（`_position_seen and not _released`）。满载 runner
  事件循环被饿过 0.5s 时，取消落在 `_position_seen=True` 之前 → 不发 cancel POST，其后 40×0.05 轮询
  救不回。本分支未改该链路（测试归属 model-queue-client 批次），属既有测试的时钟假设缺陷，非产品回归。
- **修复方式**（7cee66f0）：测试改状态同步——`_with_transport` 记录工厂装配的 tracker，取消前
  `wait_until(tracker.queued)` 为真，取消后以 `wait_until` 等 shielded cancel 落地，替换固定 sleep 与
  40×0.05 轮询，不抬任何等待预算；`aixcoding/tests/llm/conftest.py` 增设本区域 `wait_until`
  （与 catalog/tui 区域同一习惯，不与 tests/support 共享失败域）。
- **fails-before/passes-after 探针**（修复会话执行，结论记录于 7cee66f0 提交说明；探针验证后已删除）：
  首帧延迟 2s 场景——旧写法复现 CI 原签名 `assert 0 == 1`，新写法同场景通过；修复后
  `aixcoding/tests/llm` 全区 305 passed、该文件 5 轮连跑稳定、ruff check 与 format --check 通过。
- **CI 绿证据**：head 7cee66f0 全绿——`AIxCoding Tests` run 445（id 49778098862）与
  `AIxCoding Upstream CI` run 338（id 49778098952）均 success，「Custom tests (ubuntu-latest)」success。
- **第 3 轮整改会话本地复验**（2026-12-16，Windows，`uv run` venv Python 3.14.10）：
  `uv run pytest aixcoding/tests/llm/test_model_queue_cancel.py -n0 -q -m "not integration and not gc_calibration" -p no:cacheprovider`
  → **39 passed，3 轮连跑稳定**；`uv run pytest aixcoding/tests/llm -q -m "not integration and not gc_calibration"`
  → **305 passed in 12.26s**（与修复会话记录一致，含 test_gateway_status_v2.py 148 例）。
  第 3 轮评审「本机无 Python 3.14、pytest 未复跑」的环境限制在本会话不成立，pytest 证据由「以 CI 绿为准」
  升级为实跑复现。
- **范围与归属**：两文件 test-only（`conftest.py` +35/−2、`test_model_queue_cancel.py` +22/−9），
  零上游、零产品代码、无新 marker、R2 清单不变——按 PR #154 先例不触发 design 重签；PR 描述改动清单
  同步补列两文件（PR 侧动作）。第 3 轮评审 m1（`wait_until` 未用的 `pilot` 参数，惯例平移）按评审意见
  本 PR 不改，如收敛另开批次统一处理三份复制。



