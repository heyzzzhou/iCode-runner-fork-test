# 需求：网关 8 位状态码（`S00…`）适配（v2 批次）

> 分支：`feat/llm-status-code-retry`（从 `main_aixcoding_cli` 摘出，只含错误码与重试内容）。批次最初在
> `feat/llm-status-code-v2`（自 `main_aixcoding_cli_0.38.0` 拉出）上开发，2026-12-11 摘取到当前分支，见 `plan.md` 状态节。
> 前序批次：`llm-status-code-adaptation`（v1，依据 2026-12-02 版规范，已上线）
> 本文只记需求与裁决；方案见 `design.md`，实施见 `plan.md`，验证见 `verification.md`。

## 1. 需求来源

- **权威契约**：网关团队《LLM 请求链路统一错误码说明（错误码 ↔ 错误信息一一对应）》
  （2026-12-09_01 版，`reference/llm-telemetry-status_20261209_01.md`）。
- **缺口兜底**：按 2026-12-08 版桌面端契约（责任人确认）：数值码 / 文案 / `providerCode` 全不变，
  ACP 只多 `errorCode`。
- **落地方式**：沿用本仓库既有批次管线（ADR-0012），新批次、新分支，不在 0.38.0 分支上开发。

## 2. 核心准则（责任人 2026-12-08 裁决）

1. **纯增量、向后兼容**：数值状态码、错误文案、`providerCode`、`kind`、重试时序、退避序列、
   去重规则、排队三态帧保持现行为。唯一语义变更是 2026-12-10 确认的重试规则：`S00R` 系列不重试，
   其他 `S00…` 码均重试；旧版非 `S00…` 错误码的 `retryable` 不变。
2. **旧版本必须继续工作**：未适配的调用方（桌面端旧版本）按原有 `providerCode` / `httpStatus` /
   数值码分支时结果与现在完全一致；新增字段不得改变任何既有字段的取值或出现与否。
3. **错误日志必须记录新的 8 位码**：每条网关失败的技术日志（detail 通道与主日志）都要带上
   `S00…` 码；这是本批次可验证的硬要求，不因"只新增字段"而降级为可选。
4. **认不出的码不得变成静默降级**：未知 `S00…` 码按数值状态取粗粒度 kind（既有 `verdict_for`
   行为），并记日志；不允许因新增码导致分类为 `unknown` 且无记录。

## 3. 范围

### 3.1 纳入

| 面 | 要做的事 |
|---|---|
| 流内（`stream_error` / `queue_rejected` 帧） | 识别 8 位码（帧内 `error_code`，与既有 `err_code` 并存）；码表按 8 位码索引，旧码名继续可用；`S00R` 不重试，其他 `S00…` 重试 |
| 非流式（带外真实 4xx/5xx） | 用响应头 `x-csas-status-code`（兼容拼写 `x-csas-staus-code`）与响应体 `code` 还原真实数值与 8 位码；在真实 HTTP 状态之外，按统一前缀规则覆盖 `retryable` |
| ACP 出口 | `_chrys/error`、`_chrys/retry_attempt`、`session/prompt` 失败响应**新增** `errorCode` 字段；既有字段一个不改 |
| 排队拒绝帧 | 增加 `errorCode`，`status` / `code` / `message` / `traceId` 保持旧形态 |
| 日志 | detail 通道与主日志记录 `S00…`（含网关 trap 字段 `detail` 原文时按既有 500 字符上限截断） |
| 展示 | **任何**模型服务失败，只要上游返回了错误文案（不限状态码、不限厂商），TUI 首行 / 重试横幅就展示该原文；ACP `hint` 保持类别模板（责任人 2026-12-08 重签裁决，见 `design.md` 确认意见④）；只有上游没给文案时才用类别模板（如「模型服务限流：请求过于频繁。」）；终态卡不再重复原文行 |
| 文档 | 本批次 6 件套（requirements / reference / design / plan / test-plan / verification / self-review）+ 开发完成后由责任人另出桌面接口文档 |

### 3.2 不纳入（本轮明确不做）

- 不改任何数值状态码、任何错误文案、`providerCode` 的取值与语义。
- 不改退避序列、重试预算、去重规则、排队位置/放行帧结构；仅按 2026-12-10 确认的
  `S00R` 前缀规则覆盖新码的 `retryable`。
- 不做桌面端接口文档（责任人 2026-12-08 决定：开发完毕后再出）。
- 不含上一轮"展示模板 vs 网关原话"议题（该增补已回滚，见 §5）。

## 4. 映射摘要（`S00…` ↔ 旧 errCode ↔ 数值 ↔ 现 kind/可重试）

仅列与现表**有交集**的部分；完整 Codebook 在 `reference/` 原文第三章，逐条落表在 `design.md`。

| 域 | 8 位码示例 | 旧 errCode | 数值 | 现 kind / 可重试 | 变化 |
|---|---|---|---|---|---|
| RA | `S00RA001` | `INVALID_REQUEST` | 422 | — / 否 | R 前缀统一不重试 |
| RA | `S00RA004` | `INVALID_MODEL` | 400 | `REQUEST_REJECTED` / 否 | 数值 404→400（**需裁决是否跟随**） |
| QB | `S00QB001` | `UPSTREAM_TIMEOUT` | 408 | `REQUEST_REJECTED` / 是 | 非 R 前缀统一重试 |
| QB | `S00QB012` / `S00QB013` | 限流 QPS / RPM（原无 errCode） | 429 | `RATE_LIMITED` / 是 | 新增码 |
| RP | `S00RP001` | `MODEL_PERMISSION_DENIED` | 403 | `AUTH_FAILED` / 否 | R 前缀统一不重试 |
| QQ | `S00QQ001` | `QUEUE_FULL` | 429 | `RATE_LIMITED` / 是 | 新增码 |
| QQ | `S00QQ005` | `QUEUE_CONTINUATION_ERROR` | —（未归码） | 现表无此项 | 新增码；非 R，按规则可重试 |
| UM | `S00UM<模型错误码>` | `STREAM_DATA_ERROR`（模型侧） | 502 | `SERVER_ERROR` / 是 | 前缀规则，不可穷举 |
| UN | `S00UN<HTTP码>` | `STREAM_GATEWAY_TIMEOUT` / `STREAM_DATA_ERROR` | 408 / 502 | `REQUEST_REJECTED` / `SERVER_ERROR` | 前缀规则 |

## 5. 决策记录

| 日期 | 决策 | 说明 |
|---|---|---|
| 2026-12-08 | 契约以网关 2026-12-07 版为准，缺口以 2026-12-08 版桌面端契约为准 | 责任人裁决 |
| 2026-12-08 | 纯增量、向后兼容，只新增 8 位码维度 | 责任人裁决；不得触碰既有取值 |
| 2026-12-08 | 错误日志必须记录 8 位码 | 责任人裁决；作为验收项 |
| 2026-12-08 | 三份桌面端草稿作废 | 结论互相冲突且被 v3 取代；后续以 2026-12-08 版桌面端契约为准 |
| 2026-12-08 | 上一轮「展示用网关原话」增补回滚 | `design.md` 已回滚至 v1.9，3 条登记行同步消失；该议题独立，将来需重新签认 |
| 2026-12-08 | 新批次、新分支开发 | `feat/llm-status-code-v2` |
| 2026-12-08 | 只要上游返回了错误文案就展示上游的，上游没返回才用模板；**不限状态码**（不针对 429 单点） | 责任人 2026-12-08 澄清；展示层纳入本批次（同日的 A′ 增补曾单独签认后回滚，本次以「上游文案优先」的通用口径重新纳入） |
| 2026-12-08 | 同日重签（选项二）：ACP `hint` 保持分类模板，上游文案只进展示消息（TUI 首行、重试横幅） | 责任人裁决，`design.md` 确认意见④；理由见 design §D「`hint` 的裁决」 |
| 2026-12-08 | 非流式 HTTP 状态**不**统一为 500，与以前一致 | 责任人确认；`reference/` §6「统一 500」是目标契约而非现状，故不做状态归一，分类逻辑零改动 |
| 2026-12-08 | 8 位码（含透传 `S00UM…`/`S00UN…`）在帧内统一用 `error_code` 字段 | 已与其他客户端商定，与需求文档示例一致；文档 6.4 表头的 `llm_code` 视为笔误，不再兼容 |
| 2026-12-10 | `S00R` 系列不重试，其他 `S00…` 码均重试 | 责任人确认；按前缀统一处理，覆盖当前 RA/RP 及未来其他 R 场景；旧版非 `S00…` 错误码保持原行为 |
| 2026-12-10 | `S00QB007`（用户主动停止）由服务端移除，不再出现 | 不作为特殊重试否决项；现有非 R 统一重试规则覆盖 |

## 6. 验收标准

1. 流内 `stream_error` / `queue_rejected` 帧带 8 位码时：`kind` 与今天一致，detail 与主日志出现该码；
   `retryable` 按前缀规则判定：`S00R…` 为 `False`，其他 `S00…` 为 `True`。
2. 非流式网关失败（HTTP 状态沿用真实 4xx/5xx）：`statusCode` 与今天相同、`providerCode` 保持旧名、
   `errorCode` 为新码；`kind` 不变，`retryable` 与流内使用同一前缀规则。
3. 旧形态输入（只有旧 `err_code` / 只有数字 `code` / 无码）行为与今天完全一致（回归用例钉死）。
4. ACP 三个通道只在原字段之外多一个 `errorCode`；旧字段取值逐字相同（行为锚定双向断言）。
5. 上游未给错误文案时（无 carrier / message 为空）展示与今天完全一致：仍用类别模板。
6. 任何模型服务失败，只要上游给了错误文案：TUI 首行、重试横幅均为该原文（不限状态码、
   不限厂商）；ACP `hint` 保持类别模板（责任人 2026-12-08 重签裁决，见 `design.md` 确认意见④）；
   上游未给文案时才用类别模板。以队列满 429（「模型排队已满，请稍后重试」）为回归样例：
   终态错误卡只有一行，不再出现 `QUEUE_FULL: …` 的重复行。

## 7. 开放问题（实施时按"两种拼写都读"绕过，不阻塞）

1. ~~流式帧字段名：`error_code` 与 `llm_code` 并存~~ —— 已裁决（2026-12-08）：**统一 `error_code`**。
2. 响应头拼写：`x-csas-status-code` 与 `x-csas-staus-code` 并存，是否后者为笔误？
3. 6.4 示例的 `error.code: 500` 与表格"上游 HTTP 码"、附 4.3"500 固定值"三者不一致。
4. ~~`S00QQ005`（`QUEUE_CONTINUATION_ERROR`）"未归码"：无数值状态时是否仍按 502 处理？~~ —— 已裁决：按 502 / `SERVER_ERROR`，2026-12-10 起按非 R 规则可重试。
5. ~~网关统一 500 是否也覆盖排队被拒与 `/cancel`~~ —— 已由责任人确认：**不统一 500**，现状即真实状态。

## 8. 包装异常下的网关失败识别（2026-12-15 增补；方案正文见 `design.md` §十二，已签认——确认意见⑩ / ⑪）

> 背景：PR #182 / #183（提交 `05121b96`）修复了**带外**载体在 `ChatClientException` 包装下丢失 8 位码的问题。
> 同一读取缺陷在**流内识别**与**排队帧字段读取**两条路径上同样存在：LLM 客户端把 SDK 失败包进
> `ChatClientException`（内层异常保留在 `__cause__` 与 `args[1]`）后，只读顶层异常的读取点全部失明。
> 本增补把这两条路径补齐为"沿显式异常链读取"，使包装与未包装两种输入的行为一致
> （唯一收紧：`_exception_summary` 的 `status_code` 从原样透传改为只接受非 bool 整数，仅影响 detail 卷日志）。
>
> **触发条件说明（独立复审 major-2，已如实修订）**：当前生产接线中，`guard_queue_frames` 包裹的是
> `aiter(sdk_stream)`，位于 `updates()` 的包装**之下**，因此流内识别与排队帧实际收到的是**裸 SDK 异常**；
> 只有带外 `observer.py::ExchangeRecorder.failed → attach_outband_failure`（`05121b96`）处于包装之上。
> 本增补因此属于**防御性同源补全**：它保证"若包装形态变化（Responses 客户端接入守卫、上游 `_service_error`
> 位置调整、任何把包装异常送入守卫的接线）时流内与排队帧不会重演 `05121b96` 之前的失明"。
> 是否保留这批防御性改动属 R5（最小变更）范畴，**待责任人裁决**。

### 8.1 需求

1. 网关失败被 `ChatClientException`（或任何保留显式链的包装）包裹时，状态码管线的每一环都必须与未包装时一致：
   流内识别 → 码表裁决 → carrier → 分类 `retryable` 覆盖 → `failure_facts` → ACP 字段 → TUI 追码 →
   排队拒绝通知（`rejected` / `reject_message` / `traceId` / `raw`）→ 双卷日志。
2. 读取口径与分类器同源，且**只选一个节点**：沿**显式**链（`__cause__`、`args` 中的异常、异常组成员）前序查找
   第一个"body 命名了网关码"的节点（`gateway_status.translate.gateway_node`），流内识别与排队帧字段读取
   都从这一个节点读，绝不读 `__context__`，不越过已有 HTTP 响应的节点继续向下
   （复用 `foundation.errors.iter_explicit_graph`，不复制遍历实现）；链上没有任何网关节点时，
   排队帧退回读顶层异常本身，保持非网关路径的既有行为。
3. 包装不得放宽识别门槛：只带数字 `code`、别家 provider 的 `error.code`、畸形 `S00…` 串在包装下仍不翻译、不挂载体。
4. 上游接触面保持为零：本增补只改定制目录内文件，不改任何上游文件。

### 8.2 验收标准

1. 包装场景下 `translate_gateway_failure` 的翻译结果（`code` / `kind` / `retryable` / 网关原文 message）与 carrier 五字段
   与未包装一致，`failure_facts` / `failure_fields` 输出随之一致。
2. 包装场景下排队拒绝仍按网关原码通知前端：`rejected`、`reject_message`、`trace_id`、`raw` 与未包装一致；
   `terminal_queue_rejection` 在包装下仍识别终态码并保留网关原文；多节点链上翻译与通知取**同一个**网关节点。
3. 未包装输入的行为零变化：既有回归用例全绿（`aixcoding/tests/llm` 286 例基线不回归）。
4. 差异面只落在 `src/chrys/service/aixcoding/**` 与 `aixcoding/tests/**`。
5. 遍历健壮性：单个节点属性抛异常时被跳过；整条链无法遍历时不得用新异常顶替原始失败。

## 9. 流式建流失败的带外追码（2026-12-16）

### 9.1 背景与问题

主对话的**流式**请求（`stream:true`）在建流阶段收到真实 HTTP 401（响应头 `x-csas-status-code: S00RA003`，
body 为 contract B），TUI 展示了网关文案但未追加 `(S00RA003)`。既有带外挂载只覆盖非流式失败，流式失败未纳入。

### 9.2 目标

1. 流式请求在建流阶段（SDK 抛 `APIStatusError`、被包成 `ChatClientException`）失败时，仍能沿响应头挂上 carrier，
   `failure_facts().unified_code` 拿到 8 位码，TUI 追加 `(S00…)`；挂载**不依赖轨迹 trace 存在**
   （无 trace 的裸客户端同样挂上，方案切换后新增的覆盖面）。
2. 不改变 trace 所有权：挂载经 wire 出口独立完成，non-owned 流的失败只挂 carrier，不关闭/abandon 由 loop
   持有的 trace；owned 流失败保持上游原状（经 `failed()` 挂 carrier 并以 ERROR 关闭 exchange）。
3. 码表、识别门槛与非流式行为逐字不变；流式失败挂上 carrier 后，其 `retryable` 由 `classify_error` 读取并覆盖
   `transient`，ACP `failure_fields` 的 `errorCode` / `retryable` 与挂载 detail 日志首次在流式主路径生效。
   这是责任人 2026-12-10 确认的「R 域不重试、其余重试」统一规则贯通至流式路径，已在确认意见⑫明确接受、
   ⑬沿用（含「排队重复/取消/正在执行/未找到」等非 R 码今后按该规则重试）；详见 design §13.9。

### 9.3 验收标准

1. 真实 `APIStatusError`（响应头 `S00RA003`）→ `ChatClientException` → 真实 `ResponseStream`（生成器抛错）→
   经真实 `WireClient._inner_get_response`（无 observer 的裸客户端），消费流后冒出的异常带 carrier，
   `failure_facts().unified_code == "S00RA003"`，TUI 追码文本含 `(S00RA003)`。
2. 同一失败在 loop 下传 trace（non-owned）时，carrier 照常挂上，trace 仅记 STARTED marker
   （`finished` / `abandon` 均不发生）。
3. 既有网关测试（148 例）、定制 llm 全量（305 例）、上游 wire_client/observer 镜像（48 例）零回归；
   owned 流失败经 `failed()` 关闭 exchange 的上游原状行为由定向用例锚定。
4. 真实 `ResponseStream` 建流失败（带 `__cause__` 的包装异常）经 wire 出口挂上 carrier 后，
   `classify_error().retryable` 跟随 carrier：R 域码（如 `S00RP001`）为 `False`、非 R 码（如 `S00UM1001`）
   为 `True`，且 `failure_facts` 与 ACP `failure_fields` 的 `retryable` / `errorCode` 与之逐字段一致
   （对应 design §13.9、测试 T38）。

详见 `design.md` §十三。
