# 设计：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-16
- 确认意见：无特殊意见，若必须更改上游代码，尽量少而集中，或者新增定制文件，然后导入到上游文件里。2026-12-08 追认：①R2 清单新增 2 行测试夹具——tests/foundation/i18n/_error_catalog_oracle_ids.py（+1）、tests/app/tui/screens/test_model_config_test_button.py（+5/−2）；②展示例外集（context_overflow / content_filtered / stream_truncated 保留模板，其余上游文案优先，方案 A）；③帧内 8 位码统一使用 error_code 字段。2026-12-08 重签（选项二）：④ACP hint 保持分类模板，上游文案只进展示消息，新增定制点 hint-behind-provider-text、acp-hint-keeps-template；⑤R2 行数按实际更新（display.py +59、acp/errors.py +22/−7、facts.py +10/−1、event_handlers.py +37/−11、observer.py +11、failures.py +2、test_model_config_test_button.py +7/−3、test_error_display.py +63/−1）；方案与验收结论不变。2026-12-09 追认：⑥TUI 错误/重试/子 Agent 暂停消息在 unified_code 非空时追加 (S00…)，ACP message/hint 与日志保持不变；新增定制点 tui-error-shows-unified-code。2026-12-10 追认：⑦R2 清单按实际快照修正，event_handlers.py 由 +37/−11 调整为 +46/−13；新增 on_queue_status 优先按 raw 中的统一码判定排队拒绝是否保留重试卡，复用 llm-status-code-adaptation:tui-keep-retry-card-on-retryable-rejection，不新增 marker；其余方案与验收结论不变。2026-12-10 追认：⑧govern R2/R3 门禁对账补登——4 个测试夹具的 `# AIxCoding gateway status v2:` 标记登记为定制点 test-unified-code-fixture、test-provider-text-kind、test-provider-text-msgid、test-rollback-renderer-code；R2 清单新增 tests/orchestration/engine/test_rollback_swap.py（+4/−1），3 行测试夹具行数按实际更新；方案与验收结论不变。2026-12-11 追认：⑨接受第 3 轮复审结论：blocker-1（QA/QP 别名可重试）接受为已知风险，维持“R 域不重试、其余重试”，后续重试策略调整时统一处理；blocker-3（无 trace 调用不挂 carrier）维持非目标；其余 7 项整改已复测确认。本轮 R2 清单 4 文件行数与登记计数 1→7 一并追认，行数按主干 merge-base 实际值修正 test_model_config_test_button.py 为 +32/−3，§十一补登死代码清理记录；error-pipeline.md 场景二示例输出已改为 retryable=true。方案与验收结论不变。2026-12-15 追认：⑩§十二 增补（包装异常链读取）方案通过：节点选择集中到 gateway_status.translate.gateway_node，流内识别与排队帧字段读取读同一节点，链上无网关节点时读顶层（与改动前逐字一致）；零上游改动；新增行为锚定 T24–T32，aixcoding/tests/llm 295 passed。独立复审 major-2 裁决：保留；minor-5 裁决：补一条链上门槛用例钉住现状。方案与验收结论不变。2026-12-15 追认：⑪§12.5 第 7 条与 test-plan T33（链上内层 err_code 宽松规则门槛用例，仅锚定现状、不放宽也不收紧）通过，签认后实施。2026-12-16 追认：⑫§十三增补（流式建流失败经 cleanup hook 挂载带外网关码）方案通过：全部流均挂 cleanup hook，abandon 收尾保留 owned 守卫；R2 清单新增 observer.py（§十三增补）+4/−6，新点 stream-outband-carrier-attach、stream-abandon-stays-owned（复用 outband-carrier-attach，计数不变）。副作用裁决（B-2）：接受——主回合流式失败的带外 carrier 首次经 classify.py 的 retryable 覆盖 transient，ACP failure_fields 的 errorCode/retryable 随之生效；此为本人 2026-12-10 确认的“R 域不重试、其余重试”统一规则贯通至流式路径，非新语义，requirements §9.2.3 与 PR 描述的非目标按事实改写，并补真实流 R 域与非 R 码各一例、带 __cause__、断言 classify_error().retryable 跟随 carrier 的测试。ADR-0012 偏差一并追认：代码先于签认落地系按本人 2026-12-16「帮我修复，我重新签认」授权，现予确认。方案与验收结论不变。2026-12-16 追认：⑬§十三方案切换（方案 X）通过：流式建流失败的带外挂载由 observer.py 两处守卫级改动（⑫ 所签）改为 wire_client.py `_inner_get_response` 流出口单点接线（+9/−1，单 marker）+ 定制包 `attach.py::install_stream_failure_hook`（幂等全吞错）；observer.py 回退至上游原状，原 R2 行与 stream-abandon-stays-owned 登记随回退撤销，stream-outband-carrier-attach 落点改记 wire_client.py；本切换取代 ⑫ 对 §十三方案的裁决，⑫ 的 B-2 副作用接受裁决（语义不变）由本条沿用确认；由此新增覆盖「无 trace 裸客户端流失败」场景，非流式无 trace 仍为非目标。测试改锚定真实 `_inner_get_response`（T34–T41 八条），requirements §9.2/§9.3 同步改写。ADR-0012 偏差一并追认：代码先于 ⑬ 签认落地系按本人 2026-12-16 的明确指令先行实施，现予确认。方案与验收结论不变。
> （R10）以上四栏由责任人本人填写，AI 不代填；本批次含 R2 改动，签认前不动上游代码。

> **2026-12-10 增补（R2 行数修正已追认）**：责任人已确认 `S00R` 系列不重试、其他 `S00…` 码均重试，
> `S00QB007` 由服务端移除。`event_handlers.py` 已按实际快照修正为 `+46/−13`，排队拒绝判定纳入 R2
> 描述；责任人已于确认意见⑦追认。

## 一、问题与目标

网关在 v1 的 errCode 家族上补一个 8 位码 `S00…`，同时保留旧 errCode、数值状态码与错误文案。客户端只做
**纯增量**：

1. 流内帧（`stream_error` / `queue_rejected`）带 8 位码时能识别；`kind` 保持现状，`retryable` 按
   2026-12-10 确认的统一前缀规则覆盖；
2. 非流式失败的 HTTP 状态**不归一**（责任人 2026-12-08 确认：现状即真实 4xx/5xx），只把 8 位码读出来；
   分类逻辑仅新增一个通用钩子，读取定制层已算好的 `retryable`；
3. ACP 三个出口在既有字段外新增 `errorCode`，既有字段逐字不变；
4. 上游给了错误文案时，展示该文案而不是类别模板（例：队列满 429 → 「模型排队已满，请稍后重试」，
   而不是「模型服务限流：请求过于频繁。」）；
5. 日志记录 8 位码。

## 二、方案

### A. 码表：两层、单一事实来源（`service/aixcoding/gateway_status/codes.py`，纯定制）

现表按旧 errCode 索引。改为一行同时承载两种码：

```python
@dataclass(frozen=True, slots=True)
class _Spec:
    unified: str  # S00QQ001 —— 新码
    legacy: str  # QUEUE_FULL —— 旧码（providerCode 继续用它）
    status: int  # 429 —— 数值状态（沿用原方案）
    kind: ErrorKind
    retryable: bool
```

- `_BY_UNIFIED`（RA/QB/RP/QQ/UP 定长码）为统一码事实来源；legacy 判定由 `_V1_VERDICTS` 冻结，
  旧名到统一码的反向索引从规范行派生。权威 Codebook 的 `S00UP001–004` 与
  `S00QB999` 必须收录并保留对应旧 errCode；旧 `QA/QP`、已迁移的 `QB001–004/006` 及旧 `QB011`
  仅作兼容别名保留，不改其数值与 kind。
- 前缀规则：`S00UM…` → 502 / `SERVER_ERROR` / 可重试；`S00UN…` → 后缀 `504` 映射数值 408 /
  `REQUEST_REJECTED` 可重试，其余 → `SERVER_ERROR` 可重试。**不可穷举，只按前缀判**。
- **统一重试规则（责任人 2026-12-10 确认；2026-12-11 增补终态例外）**：`verdict_for()` 在既有判定出口统一覆盖：
  `unified_code.startswith("S00R")` 为 `False`，其他 `S00…` 为 `True`；`S00QB007`（用户主动停止）与
  `S00QQ004`（用户主动取消）为显式终态例外——用户结束的动作不得被自动重发。未知 R 码同样不重试，
  未知非 R 码同样重试；旧版非 `S00…` 错误码保持冻结的 v1 判定。
- `verdict_for(code, status)` 优先级：`S00…` 精确 → `S00` 前缀 → 旧名 → 数值退化（现行 `status_kind`）。
  未知 `S00…` 码按数值退化**并单独记日志**（requirements §2.4）。
- `GatewayVerdict` 与 `carrier.GatewayFailure` 增 `unified_code`；**`err_code` 继续装旧名**，
  ACP `providerCode` 因此零变化。`GatewayFailure` 另增 `retryable: bool | None = None`，
  由 `translate.py` 与 `attach.py` 写入同一个 `verdict.retryable`，供上游分类钩子读取。

**已知偏差（待裁决）**：规范 3.2 把 `S00RA004`（`INVALID_MODEL`）数值从 404 改为 400；requirements §2
要求数值沿用原方案，本设计**不跟随**，保持 404（改动仅表里一个整数，如需跟随请裁决）。

**已裁决**：`S00QQ005`（`QUEUE_CONTINUATION_ERROR`）在规范里"未归码"，暂定 502 / `SERVER_ERROR`；
2026-12-10 起按“非 R 均重试”统一规则判为可重试，不再作为开放项。

### B. 流内识别（`gateway_status/translate.py`，纯定制）

8 位码（含透传 `S00UM…`/`S00UN…`）统一读 `error_code`（责任人 2026-12-08 裁决：已与其他客户端商定，
与需求文档示例一致；规范 6.4 表头的 `llm_code` 视为笔误，不兼容）。取码顺序：`error_code` →
`err_code`（v1 帧的原字段，任意非空串都接受，未知码按数值退化；以 `S00` 开头但不符合码形状的串除外）→
`code`（仅当命中网关旧名，即排队拒绝帧的旧形态）。`detail` 只进日志，不改 `message`。
**码形状**：固定族 `S00` + 两个大写域字母 + 三位数字；`S00UM…` 后缀为模型错误码、`S00UN…` 后缀为
三位 HTTP 状态。仅以 `S00` 开头而形状不符的串（`S00`、`S00abc`、`S00QQ0010` 等）不是网关码，
不挂载体、不改写重试判定。

### C. 带外：不归一，读码并覆盖重试判定（纯定制 + 两个上游钩子）

HTTP 状态即真实值，`kind` 保持现行判定；`retryable` 由定制层按统一前缀规则计算后覆盖。
带外只补两件事：

1. `outband.py` 从响应头 `x-csas-status-code`（兼容拼写 `x-csas-staus-code`）或契约 A 的 `error.code`
   取 8 位码并记日志。
2. `ExchangeRecorder.failed(exc)`（上游 1 点，约 12 行）用 fork 函数解析 `exc.response.headers` +
   `exc.body`，把 `GatewayFailure(status=真实状态, err_code=旧名, unified_code, trace_id, retryable)`
   挂到异常上，让非流式场景也能拿到 `providerCode` / `errorCode` / `requestId`，并供分类钩子读取。
   - 挂载点必须在 `if not self._owned: return` **之前**，否则非自有 trace 拿不到；
   - **已有 carrier 不覆盖**（流内已由队列守卫挂过）；
   - body 里的旧名只在带网关契约特征时采信（顶层数值 `code` 在 HTTP 区间，或 `error.traceId` 存在），
     避免别家 provider 的 `error.code`（如 `NETWORK_ERROR`）被当网关码改写重试判定。
3. `classify_error()`（上游 1 点，约 8 行）在既有 `transient` 计算完成后，读取
   `ProviderSignal.source` 上 carrier 的 `retryable: bool | None`；非 `None` 时覆盖 `transient`。
   上游只做属性读取、`bool` 类型守卫与全吞错，不判断 `S00R`，也不导入 service 定制包
   （`foundation → service` 违反 R9）。`owner_terminal` 等既有生命周期否决仍保留。

> 若网关日后真把非流式统一成 500，本批次不兜（那时 kind 会退化为 `SERVER_ERROR`，需另开增补补一个
> "carrier 的 kind 覆盖"钩子）。这是**非目标**，已在 §十 记录。

### D. ACP 出口：只加 `errorCode`

`FailureFacts` 增 `unified_code: str | None = None`（上游 dataclass，落在既有标记块内），
`failure_facts` 从 carrier 读取（既有标记块内），`failure_fields` 发 `"errorCode"`（既有标记块内）。
三个通道（`_chrys/error`、`_chrys/retry_attempt`、`session/prompt` 失败响应）自动同步，因为它们共用
`failure_fields`。既有字段一个不改：`providerCode` 仍是旧名，`httpStatus` 仍是真实数值。

**`hint` 的裁决（责任人 2026-12-08，选项二）**：E 的上游文案优先**只作用于展示消息**，`hint` 保持
分类模板。理由：`hint` 的契约是"这个失败意味着什么、该怎么办"（`english_hint` 的 docstring 与
`tests/app/acp/test_server_failures.py` 一致钉死），而展示消息此时已经是上游原文；若 `hint` 也取原文，
桌面端 `message` 与 `hint` 重复、丢失对策，且会把上游措辞（含掩码后的密钥片段）外发。实现：
`display.py` 的 `hint_ref()` 只在展示消息确实绑定 `error.kind.provider_text` 时回落到该 kind 模板，
其余情况（模板、自定义 display ref）原样返回；`english_hint` 以它渲染 `hint`。因此 `hint` 对既有
用例逐字不变，上游测试零改动。

### E. 展示：上游文案优先，模板只在没文案时用（通用，不限状态码）

**规则**（责任人 2026-12-08：不针对单一状态码）：只要是模型服务的失败，且**上游返回了错误文案**，
就展示该文案；上游没给文案时，才用类别模板。与具体数值（429 / 403 / 502 …）无关，也与码表无关。

**机制**（`foundation/errors/display.py`，3 处标记；第三处是 D 的 `hint_ref`）：

- 新增 msg `error.kind.provider_text`（fallback `{message}`，与其余 `error.kind.*` 同址）。
- `describe_error` 插入优先分支，位置在 `is_blank_response` 之后、`_HOSTLESS_MESSAGES` 之前：
  `result.from_model_service` 且 `result.signal.message` 非空白时，返回
  `ErrorDescription(kind, _PROVIDER_TEXT.bind(message=text))`。
  顺序理由：流停 / 溢出重发 / 空响应的专用措辞仍优先（它们描述 iCode 自己的动作），类别模板让位。
- 文案来源就是既有事实 `ProviderSignal.message`（`ProviderErrorPayload.read` 已从响应体
  `error.message` / SDK 属性里提取），**不引入新的 duck 属性和新的解析**；网关失败因为有
  `ProviderResponseError.provider_message`，天然走同一条路。
- 长度护栏：超过 500 字符按既有日志上限截断并加省略号，避免长报文撑坏单行 UI（可去掉）。

**不做的**：不改 `Error.message`（日志、轨迹、ACP `message` 仍逐字原文）；不翻译上游文案（原样展示）；
不因展示变化改动任何分类或重试决策。

**UI 追加 8 位码（责任人 2026-12-09）**：TUI 展示错误、重试提示、子 Agent 暂停消息时，若
`FailureFacts.unified_code` 非空，在展示消息末尾追加 `(S00…)`，例如
`模型排队已满，请稍后重试(S00QQ001)`。只改 TUI 渲染：不改 `display_fields` / `describe_error`，
不改 ACP `message` / `hint`，不改日志。

**例外集（责任人 2026-12-08 裁决方案 A）**：三类模板承载了上游文案给不出的信息，保留模板——
`CONTEXT_OVERFLOW`（模板给出该设的窗口值）、`CONTENT_FILTERED`（本地化原因，原文仍作证据行）、
`STREAM_TRUNCATED`（iCode 自己对流的处置事实）。其余类别（限流、队列满、鉴权、过载、服务错误、
未知码…）一律上游文案优先。

### F. 日志

- `aixcoding.detail.gateway_status` 的识别/带外/排队日志统一追加 `code=<S00…>`；
- 主日志的排队被拒行保持原措辞，仅在括号内追码，避免旧日志解析失效；
- 未知 `S00…` 码单独记一条（带业务域与数值）。

## 上游改动清单（R2）

| 文件 | 改什么 | 行数 | 登记 |
|---|---|---|---|
| `src/chrys/foundation/models/failures.py` | 既有标记块内追加 `unified_code` 字段与 docstring | +2 | 复用 `llm-status-code-adaptation:failure-facts-fields`（计数不变） |
| `src/chrys/foundation/errors/facts.py` | 既有标记块内读 carrier 的 `unified_code` | +10/−1 | 复用 `llm-status-code-adaptation:facts-gateway-fields`（计数不变） |
| `src/chrys/app/acp/errors.py` | 既有标记块内发 `"errorCode"`；`english_hint` 按 `hint_ref` 渲染 `hint` | +22/−7 | 复用 `llm-status-code-adaptation:acp-failure-fields`；新点 `acp-hint-keeps-template` |
| `src/chrys/foundation/errors/display.py` | 新 msg `error.kind.provider_text` + `describe_error` 优先分支（2 处）+ `hint_ref`（1 处），三处不相邻各自打标；`_provider_text` 折叠单行（多行文案在单行面上会变 U+FFFD） | +63 | 新点 `provider-text-display`、`hint-behind-provider-text` |
| `src/chrys/app/tui/screens/main/event_handlers.py` | `on_error` 的 `with_raw` 去重条件；经定制包 `append_unified_code` 给错误/重试/暂停消息追加 `(unified_code)`；`on_queue_status` 优先按 raw 中的统一码判定排队拒绝是否保留重试卡 | +37/−10（另 v1.10 增补 +7/−5） | 新点 `tui-display-not-repeated-as-raw`、`tui-error-shows-unified-code`；复用 `llm-status-code-adaptation:tui-keep-retry-card-on-retryable-rejection` |
| `src/chrys/service/llm/observer.py` | `ExchangeRecorder.failed` 前置的 carrier 挂载钩子 | +11 | 新点 `outband-carrier-attach` |
| `src/chrys/service/llm/wire_client.py`（§十三增补，2026-12-16 方案切换） | `_inner_get_response` 流出口 lazy 调定制包 `install_stream_failure_hook`（try/import + 全吞错，单 marker；`observer.py` 原 §十三两处改动随切换整体回退至上游原状） | +9/−1 | 新点 `stream-outband-carrier-attach`（原 `stream-abandon-stays-owned` 登记随回退撤销） |
| `src/chrys/foundation/errors/classify.py` | `classify_error` 读取 carrier 的 `retryable` 并覆盖 `transient`；属性读取 + `bool` 守卫 + 全吞错 | +8 | 新点 `gateway-retryable-override` |
| `locales/chrys.pot`、`locales/zh-Hans/LC_MESSAGES/chrys.po` | 新增 msgid `error.kind.provider_text`（zh 译文 `{message}`） | 再生成 | 生成物，无 marker |
| `tests/foundation/i18n/_error_catalog_oracle_ids.py` | 登记新 msgid（oracle 夹具与目录必须同批更新） | +2 | 新点 `test-provider-text-msgid` |
| `tests/app/tui/screens/test_model_config_test_button.py` | 新增「服务端原话优先」用例；保留模板的 kind 用例断言「描述行 + 原文」按序出现 | +32/−3 | 新点 `test-provider-text-kind` |
| `tests/app/tui/screens/main/test_error_display.py` | 覆盖主错误、重试、子 Agent 暂停的 UI 追码；多行文案折叠后终态卡不重复原文 | +80/−2 | 新点 `test-unified-code-fixture` |

## 定制点登记预告

| id | 落点 | marker 锚（prefix） | 预期计数 | 接入点 | risk | removal_condition |
|---|---|---|---|---|---|---|
| llm-status-code-v2:outband-carrier-attach | src/chrys/service/llm/observer.py | AIxCoding gateway status v2: attach the gateway carrier to an out-of-band failure | 1 | ExchangeRecorder.failed | 中 | 〔上游等价能力〕上游对带外网关失败提供结构化失败信号时 |
| llm-status-code-v2:stream-outband-carrier-attach | src/chrys/service/llm/wire_client.py | AIxCoding gateway status v2: a failed stream carries the gateway code, with or without a trace | 1 | WireClient._inner_get_response | 中 | 〔上游等价能力〕上游流失败路径自带结构化失败信号时 |
| llm-status-code-v2:gateway-retryable-override | src/chrys/foundation/errors/classify.py | AIxCoding gateway status v2: consume the customization's retry verdict | 1 | classify_error | 中 | 〔上游等价能力〕上游分类器支持异常自带显式 retryable 覆盖时 |
| llm-status-code-v2:provider-text-display | src/chrys/foundation/errors/display.py | AIxCoding gateway status v2: the service's own text outranks the kind template | 2 | describe_error | 中 | 〔上游等价能力〕上游支持失败异常自带展示文案时 |
| llm-status-code-v2:hint-behind-provider-text | src/chrys/foundation/errors/display.py | AIxCoding gateway status v2: keep the verdict template behind the service's own wording | 1 | hint_ref | 低 | 〔上游等价能力〕上游把"展示原文"与"含义提示"分层时 |
| llm-status-code-v2:acp-hint-keeps-template | src/chrys/app/acp/errors.py | AIxCoding gateway status v2: the hint keeps the verdict template behind the service's own wording | 1 | english_hint | 低 | 〔上游等价能力〕同上（上游展示层自带含义提示时） |
| llm-status-code-v2:tui-display-not-repeated-as-raw | src/chrys/app/tui/screens/main/event_handlers.py | AIxCoding gateway status v2: skip the raw line the display already shows | 1 | on_error | 低 | 〔上游等价能力〕上游错误卡自行判断展示与原文重复时 |
| llm-status-code-v2:tui-error-shows-unified-code | src/chrys/app/tui/screens/main/event_handlers.py | AIxCoding gateway status v2: append the unified code to UI error copy | 7 | `append_unified_code`（定制包 `tui_copy.py`）/ `_render_display_with_hint` | 低 | 〔上游等价能力〕上游错误展示原生支持业务码时 |
| llm-status-code-v2:test-unified-code-fixture | tests/app/tui/screens/main/test_error_display.py | AIxCoding gateway status v2: a fixture carrying the gateway's unified code | 1 | `_facts` | 低 | 随 `tui-error-shows-unified-code` |
| llm-status-code-v2:test-provider-text-kind | tests/app/tui/screens/test_model_config_test_button.py | AIxCoding gateway status v2: a kind whose template keeps the described line | 1 | `test_failure_shows_the_described_error_and_the_raw_error` | 低 | 随 `provider-text-display` |
| llm-status-code-v2:test-provider-text-msgid | tests/foundation/i18n/_error_catalog_oracle_ids.py | AIxCoding gateway status v2: the service's own error text is a new error.kind msgid | 1 | `ERROR_MESSAGE_IDS` | 低 | 随 `provider-text-display` |

## 五、R1 自查（必答）

- **能否完全不改上游？** 只覆盖流内时可以；要同时覆盖非流式自动重试则不能。当前方案已压到最小：
  上游只做"搬运/读取字段"（carrier → `FailureFacts` → ACP、展示读 carrier、分类读 `retryable`），
  业务决策（码表、前缀重试规则、文案选择、去重条件）全在 fork。
- **理想形态**：上游只做"读属性 + 类型守卫 + 全吞错 + 使用 fork 已算好的结果"，不含任何网关语义；
  各钩子均满足（各自 ≤12 行）。`classify.py` 不直接导入 service 定制包，避免违反 R9。
- **tier 落位**：码表/翻译/带外解析/载体/TUI 追码在 `service/aixcoding/gateway_status/`；上游钩子属
  foundation/acp/tui/service-llm 既有层，符合 ADR-0011。

**逐行归属（R1 对照）**：

| 上游改动 | 为什么不能零上游 | 收敛形态（现状） |
|---|---|---|
| `failures.py` / `facts.py` 增 `unified_code` | 失败事实对象由上游构造与序列化，ACP 读的就是它 | 定制层写 carrier，上游只读字段（+2 / +10−1） |
| `classify.py` 读 carrier `retryable` | 自动重试判定只在 `classify_error` 内发生 | 属性读取 + `bool` 守卫 + 全吞错（+8） |
| `display.py` 上游文案优先 + `hint_ref` | 展示消息由上游唯一生产点 `describe_error` 生成，TUI/ACP/CLI 共用 | 文案选择在定制判据，上游只做优先分支（+63） |
| `event_handlers.py` TUI 追码 + 去重 | `facts` 只在事件上，渲染函数拿不到 | 规则在定制包 `tui_copy.py`，上游每面一行调用（+37/−10） |
| `observer.py` 带外挂 carrier | 带外失败只体现为 SDK 异常对象 | 一处 `try/import` 钩子（+11） |
| `wire_client.py` §十三：流出口挂失败流 hook | 主 agent 流 `owned=False`，失败不经过 `failed()`，carrier 挂不上；无 trace 的裸客户端更无从挂起 | 接线 1 处（+9/−1），网关语义全在定制包 `install_stream_failure_hook`（全吞错）；`observer.py` 回退至上游原状 |
| `acp/errors.py` 发 `errorCode` | ACP 字段由上游 `failure_fields` 组装 | 既有标记块内追加字段与 `hint` 渲染（+22/−7） |
| 上游测试 4 个 | 行为锚定必须跑真实上游函数 | 断言调整/夹具 marker，无逻辑（合计 +约 90） |

## 六、对上游隐式行为的假设（必答）

1. `ExchangeRecorder.failed` 对非流式异常必被调用（`wrap_awaitable` 的 `except BaseException` →
   `failed(exc)` → `raise`），且我们挂在 `_owned` 守卫之前；失效表现：非流式拿不到 8 位码（字段缺席，
   不产生错误展示）。
2. `ProviderSignal.source` 是承载异常本身（`provider.py::provider_signal` 首分支），`describe_error`
   已先调用 `classify_error`，读 carrier 不新增解析成本；读不到即回落模板。
3. `format_template` 以 `format_map` 代入绑定值，值里 `{}`/`%` 不被二次解析；`has_visible_content("{message}")`
   成立（`formatting.py`）。
4. 带外 HTTP 状态即真实值（责任人 2026-12-08 确认），故不改 kind；`retryable` 由 carrier 中的
   定制层判定覆盖（责任人 2026-12-10 确认）。
5. 流内 carrier 由队列守卫先挂；新钩子遵守"已有不覆盖"，两处不会互相覆盖。
6. `describe_error` 是本批次唯一需要改的展示生产点（5 处调用共享它）。
7. **"上游给了文案"有稳定来源**：`ProviderSignal.message` 对 SDK 异常取
   `ProviderErrorPayload.read(body, …message=node.message)`（响应体 `error.message` 优先、SDK 属性兜底），
   对 `ProviderResponseError` 取 `provider_message`。因此展示层不需要新解析、也不需要新 duck 属性；
   取到空串/`None` 即视为"上游没给"，回落模板。
8. **cleanup hook 在 re-raise 之前同步执行**（§十三新增依赖，2026-12-16 随方案切换修订）：`ResponseStream.__anext__`
   的失败路径把 pull 异常记入 `_stream_error`，同步执行 cleanup hooks，再清空并原样 re-raise——hook 必须在
   cleanup 期间读 `_stream_error`；上游 `response_validation.py::_observe_failure` 依赖同一时序，视为上游
   已承担的契约。失效表现：carrier 挂不到冒出的异常上。
9. **hook 抛错会顶替原异常**（§十三新增依赖）：`_run_cleanup_hooks` 收集 hook 异常并以 teardown error 重抛，
   故安装函数与 hook 全链路吞错（`attach_outband_failure` 自身亦全吞错）；失效表现：无害降级为不挂码。
10. **成功耗尽、取消与非流式结果 hook 均为空操作**（§十三新增依赖）：成功 finalize 时 `_stream_error` 为空；
    取消走 `aclose`——cleanup hooks 虽会执行（`aclose` 的 finally），但 `CancelledError` 不进 `except
    Exception`、`_stream_error` 保持为空，hook 读空即空操作；非流式结果非 `ResponseStream`，isinstance
    守卫直接跳过；带内已挂 carrier 由 `attach_outband_failure` 的「已有不覆盖」保证。与 §六假设 1（非流式
    失败必调 `failed`）合起来覆盖失败/成功/取消三态。

## 七、风险与最坏情况

- **对外可见变化**（4 处，均为自由文案或新增字段）：TUI 首行/重试横幅、无头 `Error:` 行与 `--json`
  的 `error`、ACP `hint`、ACP 新增 `errorCode`；另有非流式场景新增 `providerCode`（今天可能缺席）。
  旧客户端忽略新字段即可；但**按 `providerCode` 存在性分桶**的桌面逻辑需知会。
- **展示变化是全局的**（本次裁决的直接后果）：所有模型服务失败只要带了文案就展示原文，因此
  **非网关厂商**（OpenAI / Anthropic / New-Api 等）的英文报文也会出现在中文界面上，且可能较长
  （已加 500 字符护栏）。这是"上游优先"的预期代价，不是缺陷；若某家报文质量差，可后续单独加白名单。
- **重试语义变化**：所有非 R 的 `S00…` 码均为可重试，包括旧表曾标为不可重试的排队重复、取消、
  正在执行、未找到等场景；这是责任人 2026-12-10 确认的显式规则。`owner_terminal` 等既有生命周期
  否决仍由上游保留，不属于网关码表规则。
- **升级风险**：R2 点各有 1～2 个 marker，`gen_customizations --strict` 对账可发现漂移。
- **最坏情况**：上游重构 `describe_error` / `ExchangeRecorder.failed` / `classify_error` → 行为锚定
  测试红；属性读取失败一律回落（模板/无码/原判定），无数据风险（只读错误路径）。
- **回滚**：revert 提交 + 再生成 i18n 目录；无迁移、无配置变更。

## 八、测试锚定（行为锚定，禁止 mock 锚点；落 `aixcoding/tests/`）

1. 码表：`S00…` → 旧名/数值/kind/可重试全表断言；`S00RA…`/`S00RP…` 与未知 `S00R…` 不重试；
   其他已知、透传、未知 `S00…` 均重试；`S00UM…`/`S00UN…` 前缀；未知码退化为数值 kind 且记日志。
2. 流内：`error_code` / `err_code` 各自识别；`translate_gateway_failure → is_retryable` 使用同一前缀规则；
   只带旧名、只带数字、无码三种旧形态结果与今天逐字段一致。
   2a. 非流式：真实 `APIStatusError → attach_outband_failure → classify_error → failure_facts →
   failure_fields`，断言 carrier 的 `retryable` 同时驱动自动重试判定与 ACP/TUI 事实字段。
3. 展示：`display_fields()` 对队列满 429 返回网关文案（中英 renderer 各一次）；对**非网关** provider
   （OpenAI 式 429 + `error.message`）同样返回该原文（钉"通用"这条口径）；provider 未给 message 时
   仍是 `error.kind.rate_limited` 模板；`retry_notice=True` 同；超长文案被截断到 500 字符。
4. ACP：`errorCode` 出现且 `providerCode` 不变；旧形态无 `errorCode`；`hint` 变化被钉死。
5. TUI：`on_error` 在 display 已含原文时只写一行；不包含时仍两行。
6. 回归：`llm-status-code-adaptation` 既有用例全绿（尤其 `QUEUE_FULL` 的 kind/可重试与排队三态）。

## 九、ADR 判定

- ① 有被认真考虑并否决的备选：是（带外"状态归一"方案 S1–S4 已弃；展示层备选见 §十）。
- ② 撤销代价高：否——新增 `errorCode` 为纯增量字段，旧客户端无感；展示为自由文案。
- ③ 约束未来工作模式：否——通用机制（`ProviderSignal.message` 优先 + carrier 承载码与判定），
  后续新码只需扩表；R 域重试规则按前缀自动生效。
- ④ 依赖上游非公开接口/行为：是——`ProviderSignal.source`、`ExchangeRecorder.failed`、
  `classify_error` 的 `transient` 装配、`describe_error` 唯一生产点（已在 §六 钉死并登记 anchor）。
- → **建议不出 ADR**（与 v1.9 A1/A2 同档），由本节 + 桌面接线文档承载；呈责任人裁决。

## 十、非目标与待裁决

**非目标**：不改数值状态码（`INVALID_MODEL` 保持 404）；不改 `providerCode` 语义；不做状态归一；
不改重试预算/退避/去重；不翻译上游文案（原样展示）；不做桌面接口文档（开发完成后另出）。
唯一重试语义变更是 2026-12-10 确认的 `S00R` 前缀规则。

**待裁决**：
1. `INVALID_MODEL` 是否跟随规范改为 400（暂定不跟随）。
2. ~~展示范围是否限于网关~~ —— 已裁决（2026-12-08）：**通用**，任何模型服务失败只要上游给了文案就用上游的。

## 十一、评审整改与裁决记录（2026-12-11）

第二轮独立评审判定 Request changes（3 blocker / 5 major / 4 minor）。整改与裁决：

| 编号 | 处置 |
|---|---|
| blocker-1（QA/QP 别名可重试，与 RA/RP 相反） | **接受为已知风险**：当前规则即"R 域不重试、其余重试"；责任人 2026-12-11 明确后续可能调整重试策略，届时统一处理，本轮不改。 |
| blocker-2（多行文案 U+FFFD、终态卡重复） | **已修**：`display.py::_provider_text` 先折叠单行再截断；`on_error` 去重改为空白归一化比较；补两条测试锚定。 |
| blocker-3（无 trace 的调用不挂 carrier） | **非目标**（责任人裁决）：无 trace 路径（模型配置页"测试连接"等）不产生 ACP 会话，带外 `errorCode` 不覆盖；`ExchangeRecorder.failed` 挂点不移动。 |
| major-1（CLIENT_STOP / QUEUE_CANCELLED 可重试） | **已修**：`_TERMINAL_UNIFIED_CODES` 显式终态例外；码表、翻译链路与排队文案同步。 |
| major-2（`S00` 前缀识别过宽） | **已修**：新增码形状校验（固定族/UM/UN），畸形串不挂载体、不改写判定；补参数化用例。 |
| major-3（非网关 `error.code` 撞旧名） | **已修**：body 旧名仅在带网关契约特征（顶层数值码或 `traceId`）时采信；补用例。 |
| major-4（上游测试换了被测对象） | **已修**：恢复 RATE_LIMITED + 服务端原话用例并断言新行为；模板让位场景另留一条用例。 |
| major-5（event_handlers.py 分散、marker 不足） | **已整改**：规则归位定制包、删两处死代码、7 处 `facts` 透传补 marker（登记计数 7），§五 已补 R1 对照表。 |
| minor（hunk 口径 / 重签表述 / R1 表缺失） | hunk 口径在 plan/verification 标明为 `git diff -U0`；R1 表已补；整改记录以本节为准。 |
| minor（R2 行数） | `tests/app/tui/screens/test_model_config_test_button.py` 按主干 merge-base 的 `git diff --numstat` 实际值由 `+34/−3` 修正为 `+32/−3`。 |
| minor（死代码清理） | `on_error` 的 `manual_settings_reload_*` 分支移除 `event.facts` 透传：该分支已与主干逐字一致，`_render_display_with_hint` 不再接收 facts，属死代码清理，不改变判定；有效透传点仍为 7 处（见 major-5）。 |

## 十二、增补：包装异常链读取（2026-12-15，已签认）

> 状态：**已确认**（责任人 2026-12-15 确认意见⑩）。本节由 AI 起草；顶部四栏由责任人本人填写，
> AI 不代填、不改写（R10）。本节描述的代码与文档已随 `990bdf56` 提交并推送——**签认发生在提交之后**，
> 该治理偏差如实记录在 `self-review.md` 与 `verification.md`。
> 独立复审两项裁决（责任人 2026-12-15 选定）：**major-2 = 保留**这批防御性同源补全；
> **minor-5 = 补一条链上门槛用例**钉住现状（见 §12.5 第 7 条 T33）。
> T33 的 §12.5 增补与 `test-plan.md` T33 已由确认意见⑪ 签认，并于 2026-12-15 实施（纯测试增量，零生产代码改动）。
> 承接：`05121b96`（PR #182 / #183，带外载体沿显式异常链挂载）。需求与验收见 `requirements.md` §8，
> 管线现状见 `llm-status-code-adaptation/error-pipeline.md` §八。

### 12.1 问题

LLM 客户端在 `_service_error` 中把 SDK 失败包装为 `ChatClientException`
（`service/llm/chat_completions/client.py`、`service/llm/openai_responses/client.py`），内层 SDK 异常保留在
`__cause__` 与 `args[1]`（`inner_exception`）。网关字段（body、响应头、`status_code`、`code`、`message`）
只存在于内层节点，因此任何"只读顶层异常"的读取点在包装下都会失明。

`05121b96` 修好了带外一环（`attach_outband_failure` 沿显式链取节点并同时挂顶层）。同源的读取缺陷在另外两处存在：

1. `gateway_status/translate.py::translate_gateway_failure` 只读顶层 `exc.body` → 包装下流内网关帧不被识别、不翻译；
2. `llm_queue/queue_frames.py` 的 `_string_field` / `_body_dict` / `_trace_id` / `_exception_summary` 只读顶层 →
   包装下拒绝通知的 `rejected` / `reject_message` / `traceId` / `raw` 丢失，`terminal_queue_rejection` 失明，
   双卷日志摘要为空。

**触发条件（独立复审 major-2 的核验结论，已如实记录）**：当前生产接线中 `guard_queue_frames` 包裹的是
`aiter(sdk_stream)`，位于 `chat_completions/client.py::updates()` 的包装**之下**，因此流内识别与排队帧收到的是
**裸 SDK 异常**；`openai_responses/client.py` 不接守卫。只有带外 `observer.py::ExchangeRecorder.failed`（`05121b96`）
处于包装之上。故本增补是**防御性同源补全**：保证包装形态一旦变化（Responses 客户端接入守卫、上游
`_service_error` 位置调整、任何把包装异常送入守卫的接线），流内与排队帧不会重演 `05121b96` 之前的失明。
是否保留这批防御性改动属 R5（最小变更）范畴，**待责任人裁决**。

### 12.2 方案：流内识别与排队帧共用**同一个**网关节点

读取口径与分类器同源：复用 `foundation/errors/_walk.py::iter_explicit_graph`（前序；`__cause__`、`args` 中的异常、
异常组成员；**不读 `__context__`**；遇到自身带 HTTP 响应状态的节点后不再向下）。
节点选择集中在一个函数里：`translate` 与 `queue_frames` 都从它取节点，不各自遍历。带外的 `attach`
（`05121b96`）保持其既有口径——按"响应头或 body 码"独立选节点（带外才需要读响应头），不经 `gateway_node`；
在现网包装形态下两者指向同一内层节点。

| 读取点 | 改动 |
|---|---|
| `gateway_status/translate.py` | 新增公开函数 `gateway_node(exc)`：沿显式链取第一个"body 命名了网关码"的节点；`_body_attr` 逐节点吞掉属性异常，整条链无法遍历时返回 `None`；`_gateway_body` 改为读该节点。码表裁决、carrier 挂载（`attach(error, failure)`，挂到返回的新 `ProviderResponseError` 上）不变 |
| `gateway_status/attach.py` | `05121b96` 已落地，本节只记录：沿显式链取第一个带网关码的节点，carrier 同时挂该节点与顶层异常 |
| `llm_queue/queue_frames.py` | 新增 `_reading_node(exc)`（`gateway_node` 命中则读该节点，**未命中则读 `exc` 本身**）与 `_field(exc, name, accept)`（只读这一个节点，属性异常吞为 `None`）；`_string_field` / `_body_dict` / `_trace_id` / `_exception_summary` 改用它，不再自行遍历链 |

不变项：识别门槛（`_code_of` / `_body_code` 的网关码门槛与畸形码过滤）、码表与统一重试规则、carrier 结构、
`failure_facts` / `failure_fields` / TUI 追码 / ACP 排队通知的实现；`_failure_codes` 仍只读传入对象顶层 carrier
（两处调用传入的都是新构造对象，无需链读）。包装不得放宽门槛；链上无网关节点时排队帧读顶层，
与改动前一致（除 `_exception_summary` 的 `status_code` 类型收紧外）。

### 12.3 备选方案与否决理由

| 备选 | 结论 | 理由 |
|---|---|---|
| A. 改上游 `foundation/errors/facts.py`，让它沿显式链读 carrier | **否决** | 需要上游改动（触发 R2/R10 审批与 R2 行数追认）；而现有挂载策略已覆盖真实路径：带外由 `attach_outband_failure` 挂顶层兜住，流内的 `ProviderResponseError` 自身即顶层 |
| B. 只保留 `05121b96`，流内与排队帧不动 | **否决** | 同一缺陷在两条路径上仍可复现，管线上游与下游读取口径不一致，后续排查会被"为什么只有带外有码"误导 |
| C. 在 `gateway_status` 内自建异常链遍历并被三处复用 | **否决** | 与 `05121b96`"复用 `iter_explicit_graph`、删除本地重复实现"相悖，会产生两套遍历语义 |
| D. 在客户端 `_service_error` 处解包后再抛裸 SDK 异常 | **否决** | 触碰上游两个客户端文件、改变错误对象形态（影响既有调用方与测试），代价远大于读取侧修复 |
| E. 给 `queue_frames` 单独加"先解包再读"的私有实现 | **否决** | 同 C；且 `queue_frames` 已依赖 `translate` 的识别结果，读取口径必须同源 |
| F. 各读取点各自遍历链、各取"第一个通过类型守卫的字段"（首轮实现，独立复审 major-1） | **否决** | 多节点链上 `translate` 选"第一个命名网关码的 body"、而字段读取选"第一个 dict body"，会把外层非网关 body 当 `raw`、外层 `traceId` 当 `trace_id` 推给前端，与 carrier/翻译结论不一致；改为集中选节点（现方案） |

→ 采用现方案：定制目录内三处读取点统一沿显式链，**零上游接触面**。

### 12.4 R2 接触面与登记

无。本增补不修改任何上游文件、不新增 marker、不新增登记行。`gen_customizations.py --strict` 在当前工作区
仍 FAILED（72 error），但**全部**来自未跟踪的 `.workbuddy/pt-merged/**` 测试夹具目录；已跟踪树内 0 error。

### 12.5 测试锚定（`aixcoding/tests/`，禁 mock 锚点）

1. 流内（包装）：`translate_gateway_failure` 在 `ChatClientException(inner_exception=…) + __cause__` 下，
   翻译结果的 `code` / `kind` / `retryable` / 网关原文 message、carrier 五字段、`failure_facts` 与未包装一致（T24）。
2. 排队帧（包装）：`QUEUE_FULL` 仍翻译为可重试 `ProviderResponseError`，拒绝通知的
   `rejected` / `reject_message` / `trace_id` / `raw` 与未包装一致（T25）；`QUEUE_TIMEOUT` 仍被判终态（T26）。
3. 门槛（包装）：非网关 body（数字码 / `server_error`）在包装下仍不翻译、排队守卫仍原样透传包装异常（T27、T28）。
4. 节点同源与遍历兜底：多节点链上翻译与通知取同一内层网关节点（T29）；外层 `body` 属性抛异常时仍读内层（T30）；
   整条链无法遍历（外层 `status_code` 属性抛异常）时守卫原样抛出原异常、不产生新异常（T31）。
5. 已知边界：外层节点自带 HTTP 状态时不再下钻，`translate_gateway_failure` 返回 `None`（T32，钉住
   `iter_explicit_graph` 语义）。
6. 回归：未包装输入行为零变化（既有 v1 / v2 网关用例与排队帧用例全绿，`aixcoding/tests/llm` 286 例基线不回归）。
7. **门槛可达面（minor-5 裁决：补；确认意见⑪ 已签认，2026-12-15 已实施为 T33）**：包装链外层为非网关 body、
   内层 body 以 `err_code` 携带**码表外任意非空串**（如 `{"err_code": "WHATEVER_UNKNOWN", "code": 502, …}`）时，
   `translate_gateway_failure` 仍按既有宽松规则识别为网关失败（退化为数值 kind），且与**未包装同 body** 的翻译结果
   （`code` / `kind` / `retryable` / carrier 五字段）逐字段一致——钉住"链扫描不改变 `err_code` 规则"这一现状，
   防止以后被当作缺陷误改。**不放宽也不收紧门槛**，仅锚定现状。

### 12.6 风险

- 单节点属性抛异常：`gateway_node` 逐节点吞为 `None` 并继续（T30）；整条链无法遍历时返回 `None`，
  调用方保持既有路径、**不产生新异常顶替原始失败**（T31）。
- 早期停止（已知边界）：`iter_explicit_graph` 遇到自身带 HTTP 响应状态的节点不再向下，因此若某个包装复制了
  `status_code` / `response`，其下的网关 body 读不到且**无日志**（T32 钉住现状）。当前 `ChatClientException`
  只有 `args=(message, inner)`，不触发；触发时需改走 `attach` 侧或调整遍历策略，属待裁决项。
- 门槛风险：包装下若把非网关 body 误识别为网关失败，会污染分类与重试——由 T27 / T28 钉住。
  `_code_of` 对 `err_code` 接受任意非空串是**既有**宽松规则，链扫描把该规则的可达面扩大到内层节点（未新增规则）。
- 诊断口径：`_exception_summary` 的 `type` 仍是外层类名，`status_code` / `code` / `message` / `body` 取读取节点，
  属混合来源，仅影响 detail 卷日志；`status_code` 由原样透传收紧为"非 bool 的整数"（与 `attach._failure_for`
  对齐），字符串 `status_code`（如 `"502"`）在新日志中为 `None`。
- **选择盲区（PR #183 复审 finding-1，已知边界）**：`gateway_node` 只认 **body** 中的网关码。带外 contract B
  仅靠 `x-csas-status-code` 响应头带码、body 不命名网关码时，`gateway_node` 返回 `None`，`_reading_node` 回落到
  顶层 `ChatClientException`，其 `body` / `message` / `trace_id` 均为 `None`；包装下非网关失败的内层 `message`
  同样读不到。**当前生产接线下守卫收到裸 SDK 异常（`_reading_node is exc` 恒真），该盲区不可达**，属防御性补全
  自身的盲区、非现网缺陷。备选修复（未采纳）：`_reading_node` 回落到"第一个带 body 的显式节点"。
- 未做真实网关 live E2E（沿用批次既有风险记录）；本机 Smart Test 与定制全量套件受既有 safe-delete /
  环境问题阻断，见 `verification.md` 2026-12-15 节。

### 12.7 非目标

不改上游文件；不改识别门槛与码表；不改 carrier / 事实 / ACP / TUI / 日志口径；不改动 `05121b96` 的带外行为；
不做桌面接口文档。

## 十三、增补：流式建流失败的带外追码（2026-12-16 方案切换为 wire_client 单点挂载，责任人已签认：确认意见⑬）

> 本节由 AI 起草；顶部四栏（责任人 / 状态 / 确认日期 / 确认意见）由责任人本人填写，AI 不代填（R10）。
> 本节方案最初为 observer.py 两处守卫级改动（确认意见⑫签认）；合并前责任人裁决切换为方案 X（wire_client
> 单点挂载，目标不变），observer.py 改动整体回退、R2 行与定制点登记一并替换——由确认意见⑬签认取代 ⑫ 对
> 本节方案的裁决。⑫ 已接受的 B-2 副作用裁决语义不变，由 ⑬ 沿用确认；代码先于 ⑬ 签认落地系按责任人
> 2026-12-16 的明确指令先行实施（ADR-0012 偏差，经 ⑬ 追认闭环）。

### 13.1 问题与现场证据

内网 v0.38.0-dev-7e224b1 包实测：主对话一次 **流式** 请求（`stream:true`，profile `qwen_chat_long`）在建流阶段收到
真实 HTTP 401，响应头 `x-csas-status-code: S00RA003`，body 为 contract B
（`{"success":false,"code":401,"message":"身份验证未通过，请重新登录。",…,"detail":"token is empty"}`）。
TUI 展示了网关文案，但**没有追加 `(S00RA003)`**。CD run `49548900355`（commit `7e224b18`）已确认含
`05121b96`/`990bdf56`/`94ccff9d` 等全部既有修复，故非版本缺口。

### 13.2 根因

带外 carrier 挂载点只有一处：`ExchangeRecorder.failed(exc)`（§C2 的 `outband-carrier-attach`），且挂载位于
`if not self._owned: return` **之前**，设计上非自有 trace 也能挂到。问题在于**流式失败不经过 `failed()`**：

- 非流式：`WireCall.observe` 用 `wrap_awaitable` 包裹 awaitable，`except BaseException → failed(exc)` → 挂 carrier；
- 流式：`WireCall.observe` 走 `attach_stream`，只在 `self._owned` 为真时挂 cleanup hook（side call 自行收尾），
  主 agent 的 trace 由 loop 传入、`owned=False`，**没有 cleanup hook**；
- 本次 401 发生在 `chat_completions/client.py::updates()` 内 `with_raw_response.create(stream=True)`，
  SDK 的 `APIStatusError`（带响应头）被包成 `ChatClientException` 后从生成器冒出，`ResponseStream._pull`
  记入 `_stream_error` 并执行 cleanup hooks——但主 agent 的流没有该 hook，`failed()` 从未被调用，carrier 挂不上，
  `failure_facts().unified_code=None`，TUI 不追加码。

§12.6 已把"包装复制 HTTP 状态导致下钻停止"列为已知边界；本次是同族的**路径缺口**：§六假设 1（"`failed` 对非流式
必被调用"）只覆盖非流式，流式未纳入。

### 13.3 方案（方案 X：wire_client 流出口单点挂载，网关语义零上游）

上游只改 `src/chrys/service/llm/wire_client.py` 一处（+9/−1，单 marker）：`_inner_get_response` 末尾把
`call.observe(...)` 的返回值赋给 `observed`，随后以函数内 lazy import + 全吞错调定制包新函数
`gateway_status/attach.py::install_stream_failure_hook(observed)`——与同文件 auth 的既有接线同形。
`_inner_get_response` 是 `WireClient` 的 `@final` 钩子，三协议客户端（chat_completions / openai_responses /
anthropic_messages）全部经此唯一公共出口；`WireCall.observe` 对流原样返回同一对象，故 hook 挂在消费方
拿到的流上。

`install_stream_failure_hook`（定制包，+41/−5 含 docstring 扩展与降级日志）：对 `ResponseStream` 实例挂一个 cleanup
hook——hook 在 kernel 失败 pull 的 `_stream_error` 置位期间同步执行（§六假设 8），读到非空即调既有幂等的
`attach_outband_failure`（§六假设 10 保证成功/取消/非流式均为空操作、带内已挂不覆盖）。安装函数与 hook
全链路吞错（§六假设 9：hook 抛错会被 kernel 以 teardown error 顶替原异常），安装失败降级记一行 detail
debug（§9 可查可追溯）。hook 经 `_stream_error_of` 读失败（上游既有访问器，service 层已有两处先例），
不 `getattr` 第一方类型。

由此：**carrier 挂载不再依赖 trace 存在**（`WireClient` 可无 observer 构造，裸客户端同样挂上），也完全不
触碰 trace 所有权——`observer.py` 保持上游原状（owned-only cleanup hook、abandon 收尾无守卫），owned 流
失败仍经 `failed()` 挂 carrier 并以 ERROR 关闭 exchange，与我们的 hook 共存且幂等不冲突。

### 13.4 备选与否决

| 备选 | 结论 | 理由 |
|---|---|---|
| A. 在 `foundation/errors/facts.py::failure_facts` 无 carrier 时现场调用 `attach_outband_failure` | 否决 | foundation→service 违反 R9；§12.3 备选 A 已否决同类方案 |
| B. 改两个 LLM 客户端（`chat_completions` / `openai_responses` / `anthropic_messages`）的 `_open_stream` except 处挂载 | 否决 | 触碰 2–3 个上游文件、分散挂点；违反 R1「少而集中」，且三协议同经 `_inner_get_response`，一处即可覆盖 |
| C. 在 `ResponseStream._pull` 异常处挂 carrier | 否决 | 上游 kernel 核心类型，接触面与回归风险远高于 wire_client 单点 |
| D. 让主 agent 流改走 owned | 否决 | 改变 trace 所有权与 loop 收尾语义，牵连遥测关闭时序 |
| E. observer.py 全流挂 cleanup hook + abandon 加 owned 守卫（原 PR 186 / 确认意见⑫方案） | 否决（合并前切换） | 挂载藏在 `ExchangeRecorder`——以 trace 存在为前提的轨迹观测对象——里：无 trace 的裸客户端静默失败（实测）；且为压制副作用须改上游所有权守卫两处（`attach_stream` 与 `_close_dropped_stream`），升级接触面更大、语义更隐晦。其已验证的场景覆盖（三协议、中途断流、取消、成功、带内不覆盖）由方案 X 等价继承 |

→ 采用 13.3：wire_client 单点接线 + 定制包 hook；`observer.py` 回退至上游原状。

### 13.5 R2 接触面与登记

仅 `src/chrys/service/llm/wire_client.py`（+9/−1，单 marker `stream-outband-carrier-attach`，落点
`WireClient._inner_get_response`）；定制包 `attach.py` / `__init__.py` 为纯定制新增（R4，非 R2）。
原 ⑫ 的 R2 行（observer.py +4/−6）与两个登记点随回退撤销——未合并前切换，id 无历史占用，
`stream-abandon-stays-owned` 不复存在。

### 13.6 测试锚定（`aixcoding/tests/llm/test_gateway_status_v2.py`，禁 mock 锚点）

锚点 = 真实 `WireClient._inner_get_response`（接线处）+ 真实 `ResponseStream` cleanup 时序；协作者替身仅用于
轨迹 sink（本地 `_RecordingSink`，仿上游 `make_context` 形态，不 import 上游 tests 设施）。

1. `test_stream_open_http_401_carries_the_gateway_code_without_a_trace`：**无 observer 的裸客户端**（⑫ 方案
   静默失败的场景）经真实 `_inner_get_response` → 真实 `ResponseStream`（生成器抛 401 包装异常）→ 消费流，
   断言冒出的异常带 carrier、`failure_facts().unified_code == "S00RA003"`、TUI 追码文本含 `(S00RA003)`。
2. `test_stream_failure_with_a_loop_owned_trace_attaches_without_closing_it`：经真实 `WireCallObserver` +
   loop 下传的 `ExchangeTrace`（non-owned），断言 carrier 挂上、sink 只有 STARTED 一个 marker（trace 的
   收尾仍归 loop，所有权语义不回归）。
3. `test_stream_failure_owned_side_call_still_closes_its_exchange`：side-call 作用域（owned），断言
   STARTED + FINISHED(ERROR) 两 marker 且 carrier 在场——observer.py 回退后 owned 行为保持上游原状，与
   我们的 hook 共存。
4. `test_stream_failure_keeps_an_in_band_carrier`：异常已带带内 carrier 时经流路径挂载，carrier 对象原样保留
   （第一个裁决获胜）。
5. `test_the_stream_hook_ignores_non_stream_objects`：`install_stream_failure_hook` 对非流对象为空操作。
6. `test_a_failing_non_stream_response_stays_unhooked`：裸客户端非流式失败不挂 carrier（isinstance 守卫，
   §13.8 非目标的现状锚定）。
7. `test_stream_failure_retryable_follows_carrier`（参数化两例）：带 `__cause__` 的真实流失败挂 carrier 后
   `classify_error().retryable` / `transient`、`failure_facts` 与 ACP `failure_fields` 的 `errorCode` /
   `retryable` 逐字段跟随 carrier（R 域覆盖可重试状态、非 R 覆盖终态）。
8. `test_a_succeeding_stream_flows_through_the_hook_unchanged`：成功流经 hook 完成 finalize，终响应逐字不变
   （不挂 carrier 为结构性保证——成功路径 `_stream_error` 为空，§六假设 10；独立评审 minor-2 采纳）。

### 13.7 验证证据

见 `verification.md` 2026-12-16 方案切换节：网关文件 148 passed，定制 llm 全量 305 passed，上游
`tests/service/llm/test_wire_client.py` + `test_observer.py` 48 passed（`test_wire_client.py` 为接线文件的
上游镜像回归；评审 AI 另复跑 `tests/service/llm` 全目录 2390 passed 与分层/惰性导入守卫 238 passed），
ty 三平台全过，ruff check / format 全绿，登记对账与文档闭环见 verification 同节。

### 13.8 风险与回滚

- 风险：hook 对每个流注册一次（每次流式调用多一次模块 import 查找与一次 isinstance，成功路径 hook 读空
  即返回）；失败路径挂 carrier 与既有 `failed()` 路径幂等共存（测试 3 锚定）。上游接触面从 ⑫ 方案的两处
  所有权守卫收缩为一处出口接线，升级冲突面更小。
- 回滚：revert `wire_client.py` 一处 + 删除定制包两函数与导出 + 删除八条测试（T34–T41）+ 移除本节；`observer.py`
  无需处理（已与上游一致）；无配置/迁移。
- 非目标：不改 HTTP 状态归一；**非流式**的无 trace 裸客户端调用仍不挂（确认意见⑨ 的非目标保持，现状由
  测试 6 锚定）；流式路径已覆盖无 trace 场景（测试 1）。重试语义与 ACP 字段的副作用见 13.9（⑫ 已接受、
  ⑬ 沿用）。

### 13.9 副作用与接受记录（确认意见⑫ 裁决，⑬ 沿用确认）

带外 carrier 不只用于展示：`classify_error`（`foundation/errors/classify.py`）读取其 `retryable` 覆盖
`transient`，`failure_facts` / ACP `failure_fields` 读取 `unified_code` 发 `errorCode`，`attach.py` 的挂载
同时写顶层异常与内层节点，每次挂载各记一行 detail 日志。本 PR 前，主 agent 的 HTTP 层流式失败
（`owned=False`）从不调用 `failed()`，上述消费方在流式主路径上全部不生效；本 PR 后全部生效——该语义
与 ⑫ 方案完全一致（挂载点换了、挂上的 carrier 一样），故 ⑫ 的接受裁决由 ⑬ 沿用。

实测（真实 `ResponseStream` 经 `WireClient._inner_get_response`，异常形状同 client `raise … from ex`）：

| 流式失败 | 改前 `retryable` | 改后 `retryable` |
|---|---|---|
| HTTP 503 + S00RP001（R 域） | True | False |
| HTTP 429 + S00RA001（R 域） | True | False |
| HTTP 400 + S00UM1001（非 R） | False | True |
| HTTP 500 + S00QQ002（非 R） | True | True |
| HTTP 401 + S00RA003（本次上报） | False | False |

同一异常上 ACP `failure_fields` 的 `errorCode` 由 `None` 变为该码，`retryable` 随之变化。这与责任人
2026-12-10 确认的「R 域不重试、其余重试」统一规则（确认意见⑦/⑨）方向一致；责任人在确认意见⑫已明确
**接受**该副作用为预期效果，并知悉 design §七点名的「排队重复、取消、正在执行、未找到」等非 R 码今后在
流式主路径上会按该规则重试；方案切换不改变该语义，⑬ 沿用确认。行为锚定见测试 T38
（`test_stream_failure_retryable_follows_carrier`）。

