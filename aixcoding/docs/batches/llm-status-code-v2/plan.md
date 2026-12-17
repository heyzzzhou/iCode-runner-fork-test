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
- [x] 提交并推送（逐条授权）：`990bdf56`、`edb196d4`（PR #182 / #183）
- [x] 2026-12-15 增补（包装异常链补全，接 `05121b96`）：`requirements.md` §8、`test-plan.md` T24–T32、
  `verification.md` 2026-12-15 节、`llm-status-code-adaptation/error-pipeline.md` §八 已落盘；
  `aixcoding/tests/llm` 295 passed、ruff / format / ty 三平台 / `check_docs.py` 通过
- [x] `design.md` §十二 草案已起草（读取口径 + 备选方案对比 + R2 接触面 + 测试锚定 + 风险 + 非目标）
- [x] `self-review.md` 追加本轮 AI 自审（2026-12-15）
- [x] 独立 reviewer 首轮复审（`verifier` 只读）：无 blocker，2 major / 8 minor；major-1、minor-1/2/3/4/6/7 已整改
- [x] `design.md` §十二 由责任人签认（2026-12-15，确认意见⑩；顶部四栏由责任人本人填写，AI 不代填）
- [x] 两项裁决已定（责任人 2026-12-15 选定）：**major-2 = 保留**这批防御性同源补全；**minor-5 = 补链上门槛用例 T33**
- [x] 责任人已把两项裁决写进确认意见⑩（R10，AI 不代填）
- [x] T33 草案已起草：`design.md` §12.5 第 7 条 + `test-plan.md` T33 与覆盖映射
- [x] 责任人签认 T33 增补（确认意见⑪）
- [x] T33 已实施（2026-12-15，纯测试增量）：`test_wrapped_inner_legacy_err_code_is_still_a_gateway_failure`；
  `aixcoding/tests/llm` **296 passed**，ruff / format / ty 三平台 / `check_docs.py` 全绿
- [x] 独立 reviewer 第二轮复审（切换模型后的主会话只读复审）：代码 0 blocker / 0 major；
  文档 minor R2-1（"三处同源"表述过宽）、R2-2（草案/统计过期）已修订
- [x] R2-3 已处理：责任人将 `model-queue-client/design.md` 确认日期恢复为 2026-12-04（该文件相对 HEAD 无改动）
- [x] 提交前核对未跟踪文件未入库：`mock_gateway.py`、`NUL`、`.workbuddy/`、`.codebuddy/`、`aixcoding/docs/pr/`、
  `error-pipeline.md` 引用的两份草稿均未入提交（PR #183 独立复审核对 diff 无混入）；文件仍在工作区，未清理
- [x] ty 的 linux / darwin 两平台补跑（三平台全绿）
- [x] 干净工作区复跑 `gen_customizations.py --strict`：PR #183 独立复审在干净工作区取得 **OK**
  （161 行 / 248 marker / 0 error / 0 warning）；本机此前 72 error 已逐行复核全部来自未跟踪
  `.workbuddy/pt-merged/**` 夹具。
- [x] PR #183 第二轮独立评审（HEAD `95e064b6`，维持 Approve）合并前 minor 已处置（2026-12-15）：minor-C
  （`test-plan.md` 覆盖映射表）、minor-D（minor-8 状态同步）、minor-A 的仓库内部分（`verification.md` §9
  自述更正）、finding-2 残留（`error-pipeline.md` §8.1）；详见 `verification.md` 第 10 节。PR 描述补列
  评审闭环提交属 PR 侧动作，由责任人处理，完成后不回写仓库

## 挂起事项

- 桌面接口文档由责任人开发完成后另行产出（本批次不做）。
- 若网关日后把非流式 HTTP 统一成 500，需另开增补补"carrier 的 kind 覆盖"钩子（design §C 注记）。
- 2026-12-15 增补的方案正文与备选对比已写入 `design.md` §十二，责任人已于 2026-12-15 签认（确认意见⑩）。
- 治理偏差（已记录，未消除）：代码与文档在 §十二 签认**之前**已随 `990bdf56` 提交并推送到
  `origin/feat/errorcode_repair`；按 R10"签认前不动代码"的约束，本轮顺序颠倒，后续批次需先签认再提交。
- 确认意见⑩ 中 major-2 / minor-5 两项裁决已由责任人填入（major-2 = 保留；minor-5 = 补 T33），
  T33 已由确认意见⑪ 签认并实施；若日后改判为回退，需另开提交 revert `990bdf56` 与 T33。

## 2026-12-15 裁决待办处理方案（major-2 / minor-5）

> **已裁决并闭环（责任人 2026-12-15 选定并签认）**：major-2 = **A 保留**（无代码改动）；minor-5 = **B 补门槛用例**
> （`design.md` §12.5 第 7 条与 `test-plan.md` T33 已由确认意见⑪ 签认并实施）。
> 四栏（含确认意见）按 R10 只能由责任人本人填写，AI 不代填、不改写；下表仅作历史决策记录。

### major-2：这批防御性同源补全保留还是回退

| 选项 | 动作 | 影响 |
|---|---|---|
| **A 保留（AI 建议）** | 无代码改动；把裁决写进确认意见⑩ 与 `plan.md` / `self-review.md` | 流内识别与排队帧在包装形态变化时不再失明；现网零行为变化（守卫仍收裸 SDK 异常），维护成本为 `gateway_node` 一处口径 |
| B 整批回退 | `git revert 990bdf56`（需授权）后推送；`design.md` §十二 保留为历史记录并标注"已回退" | 回到 `05121b96` 状态：`translate` 与 `queue_frames` 只读顶层；T24–T32 与 `gateway_node` 一并回退；带外 `05121b96` 不受影响；PR #182 / #183 需同步说明 |

建议 A 的理由：与 `05121b96` 口径一致、成本限于定制目录、零上游接触面；且包装形态一旦变化
（Responses 客户端接入守卫、上游 `_service_error` 位置调整）就会重演失明。

### minor-5：`_code_of` 对 `err_code` 接受任意非空串，链扫描扩大可达面

| 选项 | 动作 | 影响 |
|---|---|---|
| A 接受不补 | 把"既有规则、未新增"写进确认意见⑩ | 无改动；链上内层 `err_code` 任意非空串按现状识别为网关失败（与未包装一致） |
| B 补门槛用例（AI 建议） | 先在 `design.md` §12.5 与 `test-plan.md` 增补 T33（钉住现状），签认后再实施 | 测试增量，零生产代码改动；把"链上内层宽松规则"变成显式锚点，避免以后被当作缺陷误改 |

### 确认意见⑩ / ⑪

两项裁决与 T33 增补均已由责任人签认，粘贴文本已完成使命，此处不再重复（见 `design.md` 第 6 行确认意见）。

## 增补：流式建流失败追码（2026-12-16，方案已切换为 wire_client 单点挂载）

第一轮实现（observer.py 两处守卫级改动，确认意见⑫签认）在合并前被责任人裁决切换为方案 X
（wire_client 单点挂载），observer.py 改动整体回退、R2 行与登记替换，由确认意见⑬取代 ⑫ 对方案的裁决
（⑫ 的 B-2 副作用接受裁决语义不变，由 ⑬ 沿用）。以下为切换后的当前状态：

| 步骤 | 状态 | 产物 |
|---|---|---|
| 需求/验收 | 完成（随方案切换同步改写） | `requirements.md` §9（§9.2/§9.3 改为 wire 出口口径 + 无 trace 覆盖） |
| design（§十三改写为方案 X） | 责任人已签认（确认意见⑬，2026-12-16） | `design.md` §十三 + R2 清单（wire_client.py +9/−1）+ 1 条定制点登记（observer.py 两行登记随回退撤销） |
| test-plan 覆盖矩阵 | 完成 | T34–T41 八行（T34–T37/T38 随切换改写锚点，T39–T41 新增守卫、非目标与成功流锚定） |
| 实施：wire_client.py +9/−1 + 定制包 `install_stream_failure_hook` | 完成 | `observer.py` 已回退至与上游逐字一致；三协议经唯一 `@final` 出口覆盖 |
| 测试：T34–T41 | 完成，通过 | `aixcoding/tests/llm/test_gateway_status_v2.py` 八条（含 T38 参数化两例；T41 为评审 minor-2 采纳的成功流锚定）；网关文件 148 passed |
| 验证 | 完成 | `verification.md` 2026-12-16 方案切换节（含上游 wire_client/observer 镜像 48 例、ty 三平台、登记对账、文档闭环） |
| 双 AI 自审 | 完成 | `self-review.md` 2026-12-16 方案切换轮次（独立评审 AI：通过，2 minor 均采纳修复） |
| 责任人签认 | 完成 | `design.md` 顶部确认意见⑬（责任人本人填写；签认句尾过时引语经本人指令由 AI 修正为「现予确认」口径） |

> 全部完成（确认意见⑬）：§十三标题与两处状态已改已签认口径；Smart Test / 定制全量的失败甄别结论已补进
> `verification.md` 方案切换节；分支已提交推送，PR #186「评审 → 修问题 → 复审」循环进行中
> （peer review 第 2 轮裁决 Approve 附 3 minor，处置见 `self-review.md` 末节）。

### 确认意见⑬ 粘贴草稿（供责任人编辑进 `design.md` 头部确认意见，R10：AI 不代填）

> 2026-12-16 追认：⑬§十三方案切换（方案 X）通过：流式建流失败的带外挂载由 observer.py 两处守卫级改动
> （⑫ 所签）改为 wire_client.py `_inner_get_response` 流出口单点接线（+9/−1，单 marker）+ 定制包
> `attach.py::install_stream_failure_hook`（幂等全吞错）；observer.py 回退至上游原状，原 R2 行与
> stream-abandon-stays-owned 登记随回退撤销，stream-outband-carrier-attach 落点改记 wire_client.py；
> 本切换取代 ⑫ 对 §十三方案的裁决，⑫ 的 B-2 副作用接受裁决（语义不变）由本条沿用确认；由此新增覆盖
> 「无 trace 裸客户端流失败」场景，非流式无 trace 仍为非目标。测试改锚定真实 `_inner_get_response`
> （T34–T41 八条），requirements §9.2/§9.3 同步改写。ADR-0012 偏差一并追认：代码先于 ⑬ 签认落地系按
> 本人 2026-12-16 的明确指令先行实施，现予确认。方案与验收结论不变。
> （粘贴草稿已完成使命：⑬ 已由责任人本人粘贴进 `design.md` 头部确认意见，正文以 design 第 6 行为准。）


