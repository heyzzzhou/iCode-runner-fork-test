# 自评审记录：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
本文件由 AI 补充评审证据；责任人已于 2026-12-09 签认，技术 blocker 已清零，剩余 minor 见正文。
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-09
- 确认意见：无特殊意见
- 开发 AI：llm-status-code-v2 原实施会话（现有提交未记录模型标识）；Blocker 修复与文档补充为 CodeBuddy 主会话
- 评审 AI：CodeBuddy `code-explorer` 子代理（独立只读会话，两轮：初评 + blocker 修复复审）

## 2026-12-09 评审结论：技术 blocker 清零，已签认

- 轮次：2 轮（初评发现 2 blocker + 4 minor → 修复 → 独立增量复审无 blocker）。
- 方案与实现评估：主链路与两项 blocker 修复均符合 design/requirements；旧字段兼容、未知码退化与日志要求已有行为锚定。剩余 minor 为测试覆盖与文档收敛问题，不阻断本次技术修复。
- blocker 处置：2 项均已修复并复验，证据见 `verification.md`「Blocker 修复复验」。

### Blocker 处置

1. **`S00QQ008` 丢失旧码 `INVALID_REQUEST`（已修复）**
   - 修复：`codes.py` 的 `S00QQ008` 行补回 `legacy="INVALID_REQUEST"`；共享旧码的反向映射改为首行胜出，`INVALID_REQUEST → S00QA001` 保持不变。
   - 验证：正向码表、反向映射、ACP `providerCode=INVALID_REQUEST` / `errorCode=S00QQ008` 均有断言；相关定制套件 **148 passed**。

2. **未知 `S00…` 带外路径留痕不完整（已修复）**
   - 修复：`verdict_for` 对未知 S00 码保留 `unified_code`、清空 legacy `err_code`；`is_gateway_code` / `unified_code_of` 接受任意 S00 家族；流内与带外挂载均记录“网关未知状态码”；带外 observer 也能识别未知契约 A 码。
   - 验证：流内、带外挂载、observer、ACP 仅输出 `errorCode` 不输出 `providerCode` 均有断言；相关定制套件 **148 passed**。

### 复审补充修复

- 初评 minor「带外 observer 把已知 S00 码误记为 legacy errCode」已修复：`outband.py` 改用 `is_legacy_code` 区分旧码与 8 位码，并补日志断言。
- 复审提到的「未知 S00 码放在旧 `code` 字符串槽」按 design §B 不属于兼容范围：该槽只接受网关旧名，`error_code` / `err_code` 已覆盖未知 S00 码，无需扩大。

### Minor（2026-12-09 历史项，状态见后文最终复审）

> 以下保留当时评审快照；其中“13/30 条”等描述已被 2026-12-10 的 44 码全表测试取代，不再作为当前覆盖结论。

1. **码表不是 design 描述的单一事实来源**：`codes.py` 同时维护 `_GATEWAY_FAILURES` 与独立的 `_V1_VERDICTS`，存在后续漂移风险；需按 design 收敛或在 design 中明确接受双表。
2. **测试覆盖缺口**：码表参数化仅覆盖 13/30 条；缺 `ExchangeRecorder.failed` 端到端锚点；缺 TUI“display 已含 raw → 只一行”正向用例；展示测试未分别用中英 renderer 验证；未知码缺 `translate/attach → failure_facts → failure_fields` 全链路断言。
3. **测试计划漂移**：`test-plan.md` 仍把 `llm_code` 写成支持字段，与 design/实现结论相反；`tui/test_error_card_dedupe.py` 实际不存在。
4. **设计文案笔误**：`design.md` 的 `S00UN` 后缀示例写 408，reference/test-plan/实现均为 `S00UN504 → 408`。

### 验证摘要

- 目标文件测试：**39 passed**。
- 相关定制套件：**148 passed**。
- 上游回归测试：**224 passed**。
- Ruff / Format：通过。
- Ty：win32 / linux / darwin 三平台通过。
- `gen_customizations.py --strict`：通过。
- 完整 `verify.py --smart`：仍受本机既有环境限制失败，详见 `verification.md`。

### 未修项

- 无未修 blocker。
- 上述 4 个 minor 未在本轮处理，需责任人裁决修/不修。
- 责任人已于 2026-12-09 完成签认，`check_docs.py --closure` 已通过。

## 2026-12-10 重试规则增补评审（R2 已追认）

- 开发：CodeBuddy 主会话协调；`worker-module` 实施生产代码，`worker-test` 补充测试。
- 评审：CodeBuddy `verifier` 独立只读复审。
- 技术结论：未发现技术 blocker。R 前缀规则、旧码兼容、carrier 传递、classify 严格 bool/全吞错、owner 终态否决、ACP/TUI 队列一致性均通过。
- 治理 blocker：R2 行数与实际不一致。`event_handlers.py` 相对上游基线为 **+46/−13**，原清单为 **+37/−11**；设计已修正并补充排队拒绝判定描述，责任人已于确认意见⑦追认。
- 复审 minor 均已修复：
  1. 补充非 bool 与属性读取异常时不覆盖原判定的测试；
  2. 首轮码表测试扩展为当时 39 个已知 S00 码；最终复审发现权威 UP/QB999 缺失，见后续最终复审记录。
- 验证：相关定制套件 **244 passed**；上游回归 **806 passed**；分层守卫 **223 passed**；Ruff/Format/Ty 三平台/登记对账/文档校验通过。
- 未解决：完整 Smart Test 受既有 `internal_installer` 与 safe-delete 环境问题阻断；R2 已追认，最终增量复审见后续记录。

## 2026-12-10 最终增量复审：0 blocker

- 复审 AI：CodeBuddy `verifier`，只读独立复审。
- 权威码表 blocker 已修复：补齐 `UP001–004`、`QB999`，保留旧 QB 迁移码与 `QB011` 兼容别名；44 个已知码集合完整，`UP006` 不引入。
- TUI 未知码 minor 已修复：raw 或首参中的未知非 R 统一码保留重试卡，未知 R 清除；无统一码时旧 legacy 行为不变。
- 文档 minor 已修复：UN504 后缀、双表事实来源、TUI 注释、失效测试路径、历史 minor 状态与最终验证引用均已同步。
- `ExchangeRecorder.failed` 端到端锚点已补齐，未 mock 被测钩子。
- 最终验证：相关定制套件 **267 passed**；上游回归 **806 passed**；分层守卫 **223 passed**；Ruff/Format/Ty 三平台/登记对账/文档 closure 全部通过。
- 收尾复审仅余 `plan.md` R2 计数描述过时 1 个文档 minor，已改为以 `design.md` 当前 R2 表为准。
- 剩余风险：完整 Smart Test 仍受既有 `internal_installer` 与 safe-delete 环境问题阻断；未做真实网关 live E2E；`RA004=404` 与 `QQ005=502` 为已签认暂定值。

## 2026-12-15 包装异常链增补自审（AI 自审）

- 开发：CodeBuddy 主会话（本轮单会话实施，未拆分子智能体）。
- 范围：把 `05121b96` 的"沿显式异常链读取"补齐到流内识别（`translate.py`）与排队帧字段读取
  （`queue_frames.py`）；方案草案见 `design.md` §十二，需求见 `requirements.md` §8。
- 自审结论：未发现技术 blocker。
  1. 口径同源：节点选择集中在 `gateway_status.translate.gateway_node`，流内识别与排队帧读同一节点
     （带外 `attach` 按既有口径独立选节点，见 `design.md` §12.2），
     不读 `__context__`，不复制遍历实现（与 `05121b96` 一致）。
  2. 门槛未放宽：包装下的非网关 body（数字码、`server_error`）仍不翻译、守卫仍原样透传，
     已由门槛用例 T27 / T28 钉住。
  3. 遍历健壮性：单节点属性异常被跳过（T30）、整链不可遍历时不顶替原始失败（T31）。
  4. 未包装行为零变化：`aixcoding/tests/llm` **295 passed**（286 基线 + 新增 9 例）。
  5. 静态门禁：ruff check / ruff format / ty（win32、linux、darwin 三平台，针对改动模块）全绿；
     `check_docs.py` OK。

## 2026-12-15 独立复审（首轮，`verifier` 只读）与整改

- 评审：CodeBuddy `verifier`，只读独立复审（未修改任何文件）。
- 结论：**无 blocker**，2 major / 8 minor；代码层面"有条件通过"，文档/签认层面"暂不可签认"。
- 整改（本轮已完成）：
  1. major-1（选节点口径分叉）→ 集中到 `gateway_node`，排队帧读同一节点、未命中读顶层；新增 T29。
  2. major-2（问题陈述与现网接线不符）→ 文档改为"防御性同源补全 + 触发条件"；**是否保留待责任人裁决**。
  3. minor-1 / minor-2（属性与遍历兜底）→ `_body_attr` + 整链 `try`；新增 T30、T31。
  4. minor-3（早期停止未钉住）→ 新增 T32，并在 `design.md` §12.6 / `error-pipeline.md` §8.2 记为已知边界。
  5. minor-4 / minor-6 / minor-7（诊断口径、零变化边界、文档统计与引用）→ 均已修订。
- 仍待责任人裁决：major-2（保留这批防御性改动还是回退）、minor-5（是否为 `err_code` 宽松规则补链上门槛用例）、
  minor-8（提交前清理未跟踪文件：`mock_gateway.py`、`NUL`、`.workbuddy/`、`.codebuddy/`、`aixcoding/docs/pr/`、两份草稿）。
- 治理项（未闭环，如实记录）：
  1. `design.md` §十二 为**草案**，顶部四栏未填、未签认（R10）；
  2. `gen_customizations.py --strict` 仍 FAILED，72 个 error 已逐行复核全部来自未跟踪的
     `.workbuddy/pt-merged/**` 夹具，已跟踪树内 0 error；需干净工作区复跑留正式证据；
  3. 本机 Smart Test 与定制全量套件被既有 safe-delete 钩子打断，未取得失败清单，不作为通过证据；
  4. 独立 reviewer 第二轮复审未做；提交与推送未执行（逐条授权）。
- 剩余风险：未做真实网关 live E2E；`05121b96` 的带外行为本轮未复测（仅回归其既有用例）。

## 2026-12-15 责任人签认（确认意见⑩）与签认后复验

- 签认：责任人于 2026-12-15 确认 `design.md` §十二（确认意见⑩）。`model-queue-client/design.md` 的确认日期
  曾同步改为 2026-12-15，后经第二轮复审（R2-3）由责任人恢复为 2026-12-04。
- 签认后复验（全部已执行）：
  1. `uv run pytest aixcoding/tests/llm -q -n0` → **295 passed in 7.04s**
  2. `uv run ruff check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py aixcoding/tests/llm` → **All checks passed**
  3. `uv run ruff format --check <同上范围>` → **17 files already formatted**
  4. `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} <改动模块>` → **三平台 All checks passed**
  5. `uv run python aixcoding/tools/check_docs.py` → **OK**（37 ADR / 61 design / 60 self-review）
  6. `uv run python aixcoding/tools/gen_customizations.py --strict` → 仍 FAILED（72 ERROR），逐行复核
     **全部**指向未跟踪 `.workbuddy/pt-merged/**` 夹具，非 `.workbuddy` 的 ERROR 数为 **0**
- 治理偏差（如实记录）：代码与文档在 §十二 签认**之前**已随 `990bdf56` 提交并推送；违反 R10
  "签认前不动代码"的顺序要求。后续批次须先签认再提交。
- 未闭环项：
  1. ~~确认意见⑩ 中 major-2 / minor-5 两项裁决占位符~~ —— 责任人已于 2026-12-15 填入（major-2 保留；minor-5 补 T33）；
  2. 独立 reviewer 第二轮复审未做；
  3. 干净工作区复跑 `gen_customizations --strict` 未做（已跟踪树内 0 error）；
  4. 提交前清理未跟踪文件（`mock_gateway.py`、`NUL`、`.workbuddy/`、`.codebuddy/`、`aixcoding/docs/pr/`、两份草稿）；
  5. 本机 Smart Test 与定制全量套件仍被 safe-delete 钩子打断，无失败清单，不作为通过证据。

## 2026-12-15 两项裁决（责任人选定）与 T33 草案

- 裁决：**major-2 = 保留**这批防御性同源补全（`990bdf56`，无代码改动）；**minor-5 = 补链上门槛用例 T33**。
- AI 已执行（文档，无代码改动）：
  1. `design.md` §十二 状态行记录两项裁决；§12.5 新增第 7 条（T33：链上内层 `err_code` 码表外非空串仍按既有
     宽松规则识别，且与未包装同 body 逐字段一致——仅锚定现状，不放宽也不收紧）；
  2. `test-plan.md` 新增 T33 行与覆盖映射，标注"待确认意见⑪ 签认后实施"；
  3. `plan.md` 待办更新：裁决已定、T33 草案已起草、待⑪ 签认后再写测试。
- 未执行（按裁决要求）：**T33 测试代码未写**——签认前不动代码（R10）。签认后实施并复跑
  `aixcoding/tests/llm`、ruff、format、ty 三平台、`check_docs.py`。
- 待责任人粘贴：确认意见⑩ 的两项裁决文本、确认意见⑪（T33 增补）。

## 2026-12-15 T33 实施与复验（确认意见⑪ 签认后）

- 责任人已把两项裁决写入确认意见⑩ 并追加确认意见⑪（签认 T33 增补），占位符已全部消除。
- 实施：`aixcoding/tests/llm/test_gateway_status_v2.py::test_wrapped_inner_legacy_err_code_is_still_a_gateway_failure`
  ——外层非网关 body + `__cause__` 内层 `{"err_code": "WHATEVER_UNKNOWN", "code": 502, …}`，
  断言包装与未包装同 body 的 `code` / `kind` / `retryable` / carrier 五字段逐字段一致（仅锚定现状）。
  **纯测试增量，零生产代码改动。**
- 复验（全部已执行）：
  1. `uv run pytest aixcoding/tests/llm -q -n0` → **296 passed in 6.52s**
  2. `uv run ruff check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py aixcoding/tests/llm` → **All checks passed**
  3. `uv run ruff format --check <同上范围>` → **17 files already formatted**
  4. `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} <改动模块>` → **三平台 All checks passed**
  5. `uv run python aixcoding/tools/check_docs.py` → **OK**（37 ADR / 61 design / 60 self-review）
- 未闭环项：独立 reviewer 第二轮复审；干净工作区复跑 `gen_customizations --strict`；
  未跟踪文件清理；本机 Smart Test 与定制全量套件仍被 safe-delete 钩子打断，无失败清单。

## 2026-12-15 第二轮独立复审（切换模型后的主会话，只读复审）

- 评审：切换模型后的主会话，只读复审（先复审、后由主会话修订文档），覆盖提交 `990bdf56` 与其后的
  未提交改动（签认记录、T33）。
- 结论：**代码 0 blocker / 0 major**；文档 2 项 minor（已修订）+ 1 项治理观察（待责任人处理）。
- 独立复跑：`aixcoding/tests/llm` **296 passed**；只读探针（不写字节码）逐项核验：
  1. 循环显式链（`a.__cause__=b`、`b.__cause__=a`）遍历终止且仍选中网关节点；
  2. 多节点链上 `_reading_node` 指向内层网关节点、`_exception_summary` 取该节点 body；
  3. T33 现状：码表外 `err_code` + 数值 502 的 body 在未包装下被识别为 `server_error` / 可重试
     （与包装下一致，由 T33 钉住）；
  4. 链上无网关节点时 `_reading_node` 返回异常本身（除 `_exception_summary` 的 `status_code` 类型收紧外，与改动前一致）；
  5. 仅靠 `args[1]`（无 `__cause__`）的 `ChatClientException` 仍能选到内层网关节点。
- 文档 minor（已修订）：
  1. **R2-1 表述过宽**：`design.md` §12.2、`error-pipeline.md` §8.1、`self-review.md` 曾写"三处读取点都从
     `gateway_node` 取节点、不各自遍历"，但带外 `attach.py` 实际按"响应头或 body 码"独立选节点、不经
     `gateway_node`。已改为"流内识别与排队帧共用 `gateway_node`；`attach` 保持既有口径"。
  2. **R2-2 文档过期**：`verification.md` 仍写"§十二草案待签认"与"`538 insertions`"（提交 `990bdf56` 实际
     616/−18）；`requirements.md` §8 标题仍写"草案待签认"。均已更正为已签认与实际数字。
- 治理观察（已由责任人处理）：
  - **R2-3**：`model-queue-client/design.md` 的确认日期曾由 2026-12-04 改为 2026-12-15 而确认意见未变。
    责任人已选择恢复原日期 2026-12-04，该文件相对 HEAD 无改动；`queue_frames.py` 的读取口径变更
    以 `llm-status-code-v2/design.md` §十二（确认意见⑩ / ⑪）为签认依据。

## 2026-12-16 评审轮次：流式建流失败追码（design §十三，已签认：确认意见⑫）

- 轮次：独立只读审查 1 轮（CodeBuddy `verifier` 子代理），结论「有条件通过」。
- 评审对象：`src/chrys/service/llm/observer.py` 的 `attach_stream` / `_close_dropped_stream` 两处改动
  （+4/−6）、`aixcoding/tests/llm/test_gateway_status_v2.py` 四条新测试、design §十三与活文档同步。
- 通过项（独立复核）：(a) `attach_outband_failure` 确在 `failed()` 的 ownership guard 之前，non-owned 失败仍挂
  carrier；(b) 成功 finalize / abandon 对 non-owned 走空路径，owned 行为与改动前等价；(c) 两条 LLM 客户端经同一
  `attach_stream` 收口，无需分别修；(d) 测试真实驱动 `ResponseStream` cleanup 全链路，未 mock 挂载逻辑。
- 审查发现（3 项，均已修复并复验）：
  1. **R2-1 行数失真（minor）**：design/plan 写 `+2/−2`，实际 `+4/−6`（含 2 行 marker 注释）。已更正 4 处。
  2. **R2-2 验证证据错配（medium）**：`tests/service/llm/test_observer.py` 13 例只覆盖 `intermediate_text_signal`，
     被误当作 stream/所有权无回归证据。已在 design §13.7、requirements §9.3、verification 明确该 13 例的定位，
     并新增 T35/T36/T37 三条用例真正锚定所有权语义（owned 失败、non-owned 成功/abandon 四组合）。
  3. **R2-3 覆盖缺口（medium）**：原两条用例只覆盖 non-owned 失败。已补 owned 失败与 `_close_dropped_stream`
     四组合用例，现四条流式测试全过。
- 复验结果：新增 4 例 4 passed；网关文件 143 passed；定制 llm 全量 300 passed；上游 observer 13 passed；
  ruff check / format 全绿；`gen_customizations.py` 跟踪树内 0 error（两 marker 已登记）；`check_docs.py` OK。
- 治理状态：代码已按责任人「帮我修复，我重新签认」授权先行落地（ADR-0012 签认后行的已知偏差，如实记录）；
  **design.md §十三 已由责任人本人在确认意见⑫签认（R10）**。签认后本轮次闭合。

## 2026-12-16 整改复审：Request changes（B-1 / B-2）

- 轮次：评审 AI 给出 Request changes（方案与实现通过，2 项合并前必须处置）→ 责任人签认 design ⑫ → 作者侧整改 → 增量复审。
- B-1（流程 blocker，已闭合）：责任人本人在 `design.md` 确认意见追加 ⑫，追认 §十三方案、R2 新增行 +4/−6、两个定制点、
  B-2 副作用裁决与 ADR-0012 偏差；同步清理 design / plan / self-review / verification 中「待签认/待办」表述。
- B-2（major，已闭合，选择接受）：design §13.9 补「副作用与接受记录」及实测 retryable 表；requirements §9.2.3 / §9.3
  改为事实并补副作用验收；新增 T38 真实流参数化测试（R 域/非 R 码各一例、带 `__cause__`，断言 `classify_error().retryable`
  跟随 carrier）；test-plan 补 T34–T38 行。责任人已在 ⑫ 明确接受该副作用。
- 作者侧复验：新增测试、网关文件与定制 llm 套件结果见 `verification.md` 2026-12-16 整改节。
- 复审范围（评审侧）：仅审增量——design ⑫ 与「待签认」清理、B-2 落盘与 T38、CI 绿。


## 2026-12-16 方案切换轮次：§十三 改用方案 X（wire_client 单点挂载）

- 轮次：责任人裁决切换方案（未合并前）→ 作者侧实现 + 全量验证 → 独立只读评审 1 轮 → 作者侧整改 → 复验。
- 评审对象：`src/chrys/service/llm/wire_client.py`（+9/−1 流出口接线）、`attach.py`（`install_stream_failure_hook`）、
  `observer.py` 回退（与 main 逐字一致）、测试 T34–T40 七条（评审整改后为 T34–T41 八条）、design §十三 方案 X 改写稿。
- 独立评审结论：**通过**（无 blocker / 无 major）。方案三点目标（无 trace 也挂码、上游所有权守卫零触碰、
  `@final _inner_get_response` 单点覆盖三协议）逐项复核成立；时序契约（`__anext__` 失败 → `_stream_error`
  置位 → cleanup hooks → 清空 → re-raise）与吞错范围逐行核实；marker 与登记精确对账。
- 评审发现（2 minor，均采纳修复并复验）：
  1. 安装侧 `except Exception: pass` 完全静默，特性失效将无痕迹（且与 §9「降级可查可追溯」不符）。
     已改为降级记一行 `_detail_logger.debug`（与同模块 `attach_outband_failure` 的降级日志同形）。
  2. （可选）成功流缺独立锚定（旧 T37 的 success 行随回退删除）。已补 T41
     `test_a_succeeding_stream_flows_through_the_hook_unchanged`：成功流经 wire 出口 finalize，终响应逐字不变。
- 环境备注（评审 AI 提出，非本改动引入、未处理）：仓库根 `.workbuddy/`、`.codebuddy/`、`$null`、`NUL`、
  `mock_gateway.py` 等未跟踪残留物使 `gen_customizations.py --strict` 恒有 72 条 scratch 噪音
  （跟踪树内 0 错误）；建议责任人事后另行清理。
- 评审 AI 独立复验证据：`tests/service/llm/` 全目录 2390 passed；分层与惰性导入守卫 238 passed；
  `git diff main_aixcoding_cli -- src/chrys/service/llm/observer.py` 为空；`gen_customizations.py --report`
  注册行与 marker 对账成功；ty 三平台全过。
- 作者侧复验（整改后）：网关文件 **148 passed**、定制 llm 全量 **305 passed**、上游镜像 **48 passed**、
  ruff check / format 全绿（详见 `verification.md` 2026-12-16 方案切换节）。
- 治理状态：代码按责任人 2026-12-16 的明确指令先行落地（ADR-0012 偏差，经确认意见⑬追认闭环）；
  **design.md §十三 方案切换已由责任人签认（确认意见⑬，R10）**，签认句尾过时引语经本人指令修正为「现予确认」。

## 2026-12-16 PR #186 评审循环：第 1 轮（推送 688d7d0c 后）

- 轮次：独立只读评审 AI 对 PR 累计 diff（`wire_client.py` +9/−1、T34–T41、六份文档 + error-pipeline）整轮评审，HEAD 688d7d0c。
- 裁决：**有条件通过**——代码/测试/文档/登记/治理全部核实通过（三协议经唯一 `@final` 出口、时序契约逐行相符、marker 与登记精确对账、148/305/48 复现、ty 三平台全绿）；唯一合并前条件为 GitHub PR 标题与描述更新为方案 X 口径（[major]：现描述仍是⑫口径，对「唯一上游文件」的陈述与实际 diff 相反，且含已撤销的定制点与语义相反的非目标；修正文本已交责任人，本机无 `gh`，由责任人网页更新）。
- minor（2 项，均复核属实并修复）：
  1. §六假设 10 误述取消路径机制：kernel `aclose` 的 finally 会执行 cleanup hooks（`_types.py` 已核），`CancelledError` 不进 `except Exception`、`_stream_error` 保持为空，hook 读空即空操作——安全性结论不变，机制描述已改为与实际一致。
  2. `attach.py` 行数失真：降级日志整改后实际 `+41/−5`（`git diff --numstat` 复核），design §13.3 与 verification 方案切换节已由 +39/−5 回填为 +41/−5。
- 其余维度（方案实现核心区、上游接触面、测试锚定、i18n、跨平台）：未发现。
- 复验：`check_docs.py` 与 `--closure` OK、`git diff --check` 干净；本轮为 docs-only 修复，代码与测试未动（148 / 305 / 48 维持）。

## 2026-12-16 PR #186 peer review 第 2 轮（同事评审，HEAD 6636c06b）：Approve 附 3 minor + 1 major

- 裁决：**Approve**。上游接触面逐行 100% 过目、方案 T1–T4 复核通过、证据抽查全部复现（148 / 48 / ruff / check_docs / strict 0 error）、closure 对账 OK；对 self-review 第 1 轮各项声明均 confirm。
- M1 [major·合并前必须处置]（PR 描述⑫口径）：网页更新项——最终方案 X 口径文本已交责任人（标题改 wire_client 口径、正文定制包行 +41/−5），本机无 `gh` 由责任人网页更新。
- m1 [minor]（T36 docstring 对本 PR hook 无区分力）：**采纳**——docstring 改为「锚定回退后 recorder 自有路径仍挂码并关闭 exchange；wire 出口 hook 在此按设计冗余（recorder 先挂、幂等跳过）」，测试断言与行为未动。
- m2 [minor]（plan/verification 残留待办/待签文本）：**采纳**——plan.md 待办改完成态、粘贴草稿注记改已完成使命；verification 签认状态改「已签认」；顺带落实上一轮复审措辞备注（「回填为 +41/−5」）。
- m3 [minor]（§13.8 回滚「删除七条测试」）：**采纳**——更正为「删除八条测试（T34–T41）」。
- 复验：`uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q` 148 passed（docstring 改动不影响行为）；ruff check / format 全绿；check_docs / --closure OK；git diff --check 干净。

## 2026-12-16 PR #186 peer review 第 3 轮（同事评审，HEAD 7cee66f0）：Approve，附 M1 + 2 minor

- 裁决：**Approve**。核心代码（wire_client.py 接线 + `install_stream_failure_hook` + T34–T41）自第 2 轮
  零改动；CI 在 head 上两个 workflow run（Tests 445 / Upstream CI 338）全绿、`mergeable_state = clean`；
  上一轮 M1/m1/m2/m3 修复逐一核对属实；上游接触面与方案 T1–T4 独立深读维持通过。
- M1 [major·合并前处置]（CI 红修复 7cee66f0 在批次文档零记录）：**采纳，处置选项 1**——
  `verification.md` 追加「2026-12-16 CI 红修复补档」节（红 run 444 / 失败签名 `assert 0 == 1` / 根因 /
  修复方式 / fails-before-passes-after 探针 / 绿 run 445+338），PR 描述改动清单补列两文件。
  两文件 test-only（conftest.py +35/−2、test_model_queue_cancel.py +22/−9）、零上游、无新 marker、
  R2 清单不变，按 PR #154 先例不触发 design 重签；责任人 2026-12-16「按评审修正」指令知情追认。
- m2 [minor]（本档末节原止于 HEAD 6636c06b，未覆盖 7cee66f0）：**采纳**——即本节：7cee66f0 为 CI 红
  修复（非方案/代码/文档语义变更），技术评估经第 3 轮评审独立复核为「正确且优于原写法」，处置留痕如上。
- m1 [minor]（`aixcoding/tests/llm/conftest.py` 的 `wait_until` 带未用 `pilot` 参数，系 catalog/tui
  conftest 惯例平移）：**按评审意见本 PR 不改**（改了反而偏离同一习惯）；如收敛另开批次统一处理三份复制。
- 评审侧对上轮自审声明的裁决（如实记录）：m1/m2/m3 修复 **confirm**；ruff / check_docs 亲手复现
  **confirm**，148 passed 因本机无 Python 3.14 未复跑、以 CI 绿为准（部分 confirm）；「其余维度未发现」
  **reject**——7cee66f0 推送时未经自审轮次，即本节 M1/m2 处置所补。
