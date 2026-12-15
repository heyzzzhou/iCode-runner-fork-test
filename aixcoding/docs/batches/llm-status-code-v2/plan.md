# 任务清单：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-08：design 已签认（责任人 李海潮，确认日期 2026-12-08），开始实施**——分支
`feat/llm-status-code-v2`（责任人指令创建）。确认意见：上游改动尽量少而集中，或新增定制文件再由上游
导入。据此落地方案：`display.py` **不导入**任何定制模块（走既有 `ProviderSignal.message`）；
`observer.py` 用一处 `try: from chrys.service.aixcoding.gateway_status import …` 钩子，逻辑全在定制侧。

R2 清单已批准，具体文件、行数与登记点以 `design.md` 当前 R2 表为准；i18n 生成物随改动再生成。
当时三个待裁决项按 design 的暂定值执行；后续 `S00QQ005` 与展示范围已裁决，目前仅 `INVALID_MODEL`
是否由 404 改 400 仍待裁决。

**2026-12-09 当前状态**：实现、2 个 blocker 修复与直接相关验证已完成；`verification.md` 已补齐，
`self-review.md` 已记录两轮评审并由责任人于 2026-12-09 签认。复验：相关定制套件 148 passed、
上游回归 224 passed，Ruff / Format / Ty 三平台 / 定制登记对账通过。剩余 4 个 minor 见自审记录。

**2026-12-10 重试规则增补（最终复审通过）**：责任人确认 `S00R` 系列不重试，
其他 `S00…` 码均重试；`S00QB007` 由服务端移除。D8/D9 与 T19–T22 已实施，权威 UP/QB999 码表缺口
已补齐，相关套件 267 passed。`event_handlers.py` 已按实际快照修正为 `+46/−13`，排队拒绝判定纳入 R2
描述；责任人已于确认意见⑦追认，`verifier` 最终增量复审 0 blocker。

**2026-12-11 分支摘取（本批次内容随迁）**：按责任人指令，从 `llm-status-code`（`a627d513`）将
错误码与重试全部内容摘取到新分支 `feat/llm-status-code-retry`（基于 `main_aixcoding_cli` `24afbf7f`）：
12 个提交按拓扑序 cherry-pick（`-x` 记录来源），剔除混入的 CSAS 请求头与 skills 放宽两类无关内容，
本批文档随迁时删除对应段落（plan 待办与状态块 / self-review 评审节 / verification 验证节）；
`design`/`self-review` 签认字段逐字未动，`e0f150b6` 中 skills 批次两处 hunk 未随迁。
新增完整管线文档 `aixcoding/docs/batches/llm-status-code-adaptation/error-pipeline.md`
（活文档；吸收 retry-logic / desktop-wire-reference-v3 草稿并按最终实现修正 3 处口径）。
本分支的验证与审计证据见 `verification.md` 追加节；未推送。

**2026-12-11 上游改动收敛（评审 major-5 部分整改）**：按责任人裁决——
① 删除 `event_handlers.py::on_error` 中 `session_fork_failed` / `session_clear_failed` 两处追码追加
（这两类事件构造不带 `facts`，追加恒为 no-op，属死代码）；② 把追码规则从上游文件移到定制包
`gateway_status/tui_copy.py::append_unified_code`，上游 `_render_display_with_hint` 只留一行调用。
连带效果：`tests/orchestration/engine/test_rollback_swap.py` 的夹具随之恢复原状，该文件退出本批
上游改动集（R2 表与登记表 `test-rollback-renderer-code` 同步删除）。
行为逐字不变。hunk 口径：本文此前记的 15/13 为 `git diff -U0` 计数；默认 `-U3` 会把相邻块合并。

**2026-12-11 第二轮评审整改（aa860a9a 之后）**：blocker-2 修复（多行文案折叠单行 + 去重空白归一化）、
major-1 修复（`S00QB007` / `S00QQ004` 终态例外）、major-5 补 7 处 `facts` 透传 marker 与 §五 R1 对照表；
blocker-1 记为已知风险（重试策略后续统一调整）、blocker-3 记为非目标（无 trace 路径不挂 carrier），
详见 design §十一。`event_handlers.py` 对主干最终为 +44/−15（`-U0` 16 hunk）；major-2/3/4 待裁决。
R2 表、登记表（`tui-error-shows-unified-code` 计数 1→7）与 design 正文均已更新，**需责任人再次重签**。

**2026-12-11 第三轮整改（major-2/3/4）**：major-2 增码形状校验（`S00[A-Z]{2}\d{3}` / `S00UM…` /
`S00UN…`），畸形 `S00…` 串不再当网关码；major-3 带外 body 的旧名仅在网关契约特征
（顶层数值码或 `traceId`）下采信；major-4 恢复 RATE_LIMITED + 服务端原话用例并断言新行为，
模板让位场景另留一条上游用例。对应 §十一 已更新为已修。

## 待办

- [x] `requirements.md`（需求 + 裁决 + 验收）
- [x] `design.md`（2026-12-10 已签认，确认意见⑦追认 R2 行数修正）
- [x] `test-plan.md`（覆盖矩阵）
- [x] 实施 D1：定制核心 —— `gateway_status/codes.py` 两层码表 + `carrier.py` 增 `unified_code`
- [x] 实施 D2：`translate.py` 支持 `error_code` / `err_code` / 旧式 `code`（`llm_code` 按裁决视为笔误不兼容）+ 日志带码
- [x] 实施 D3：`outband.py` 读 `x-csas-status-code`（兼容拼写）与契约 A 的 `error.code`
- [x] 实施 D4：新增 `gateway_status/attach.py`（带外 carrier 挂载）+ 上游 `observer.py` 一处导入钩子（R2 新点）
- [x] 实施 D5：展示 —— `display.py` msg + 优先分支（R2 新点）；`event_handlers.py` 去重（R2 新点）
- [x] 实施 D6：ACP —— `failures.py` / `facts.py` / `acp/errors.py`（复用既有标记块）
- [x] 实施 D7：i18n 目录再生成（新增 `error.kind.provider_text`）
- [x] 行为锚定测试（`aixcoding/tests/`，禁 mock 锚点；矩阵见 test-plan）
- [x] 直接相关验证：定制 148 passed、上游 224 passed；ruff / format / ty 三平台 / `gen_customizations --strict` 通过
- [x] `verification.md` 落盘证据（R7）
- [x] `self-review.md` 责任人签认（2026-12-09，2 个 blocker 已修复，4 个 minor 见自审记录）
- [x] 2026-12-10 重试规则方案更新（确认意见⑦追认 R2 行数修正）
- [x] 实施 D8：`codes.py` 统一重试前缀规则 + `carrier/translate/attach` 传递 `retryable`
- [x] 实施 D9：上游 `classify.py` 读取 carrier 的 `retryable`（R2 新点）
- [x] 补充 T19–T22、ACP 排队 `errorCode`、TUI 排队重试卡与 `ExchangeRecorder.failed` 端到端测试
- [x] 直接相关验证：定制 267 passed、上游 806 passed、分层 223 passed；静态门禁通过
- [x] R2 行数修正重新签认（确认意见⑦）
- [x] `verifier` 最终增量复审（0 blocker）
- [ ] 提交（逐条授权，不推送）
- [x] 2026-12-15 增补（包装异常链补全，接 `05121b96`）：`requirements.md` §8、`test-plan.md` T24–T32、
  `verification.md` 2026-12-15 节、`llm-status-code-adaptation/error-pipeline.md` §八 已落盘；
  `aixcoding/tests/llm` 295 passed、ruff / format / ty 三平台 / `check_docs.py` 通过
- [x] `design.md` §十二 草案已起草（读取口径 + 备选方案对比 + R2 接触面 + 测试锚定 + 风险 + 非目标）
- [x] `self-review.md` 追加本轮 AI 自审（2026-12-15）
- [x] 独立 reviewer 首轮复审（`verifier` 只读）：无 blocker，2 major / 8 minor；major-1、minor-1/2/3/4/6/7 已整改
- [ ] 责任人裁决 major-2：保留这批**防御性**同源补全，还是按 R5 最小变更回退（现网守卫收到的是裸 SDK 异常）
- [ ] 责任人裁决 minor-5：是否为 `_code_of` 对 `err_code` 的既有宽松规则补"链上内层"门槛用例
- [ ] `design.md` §十二 由责任人签认（顶部四栏由责任人本人填写，AI 不代填；R10）
- [ ] 独立 reviewer 第二轮复审（整改后）
- [ ] 提交前清理未跟踪文件（`mock_gateway.py`、`NUL`、`.workbuddy/`、`.codebuddy/`、`aixcoding/docs/pr/`、
  `error-pipeline.md` 引用的两份草稿），不得入提交
- [x] ty 的 linux / darwin 两平台补跑（三平台全绿）
- [ ] 干净工作区复跑 `gen_customizations.py --strict`（当前 72 error 已逐行复核全部来自未跟踪
  `.workbuddy/pt-merged/**` 夹具，已跟踪树内 0 error）

## 挂起事项

- 桌面接口文档由责任人开发完成后另行产出（本批次不做）。
- 若网关日后把非流式 HTTP 统一成 500，需另开增补补"carrier 的 kind 覆盖"钩子（design §C 注记）。
- 2026-12-15 增补的方案正文与备选对比已写入 `design.md` §十二，但**未签认**（顶部四栏由责任人填写）；
  在签认前代码与文档改动保持未提交，便于按裁决回退或改口径。
- 独立复审 major-2 未裁决：这批流内/排队帧改动在现网接线下无生产收益（守卫收到裸 SDK 异常），
  属防御性同源补全；按 R5 最小变更原则，责任人可选择保留或整批回退。

