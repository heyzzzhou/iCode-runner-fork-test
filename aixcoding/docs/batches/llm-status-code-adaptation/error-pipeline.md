# LLM 网关错误码与重试：完整管线现状

> **文档性质**：管线现状活文档，纯现状描述，**不签认**。归属批次：`aixcoding/docs/batches/llm-status-code-adaptation/`。
> 本文只描述已实现的现状（识别 → 码表 → carrier → 分类 → 重试 → 事实 → 出口 → 桌面对接），
> 不含任何新的上游改动承诺；凡引用裁决处注明"见 `llm-status-code-v2/design.md`"。
> 代码依据：本分支代码（与 `llm-status-code` 在错误码/重试作用域内逐字节一致）。日期：2026-12-11；
> 2026-12-15 增补 §八（包装异常链读取），其余章节口径不变。
> 早期草稿 `retry-logic.md`、`desktop-wire-reference-v3.md` 中与本文冲突的口径（逐码重试判定、
> 非流式 HTTP 状态、errorCode 取值表）一律以本文为准，差异点在 §四/§六 内随文标注。

## 0. 管线总览

```
C 端网关错误
  ├─ 流内：HTTP 200 里的 SSE error 帧（stream_error 尾帧 / queue_rejected 拒绝帧）
  │     └─ queue_frames.guard_queue_frames → gateway_status.translate_gateway_failure
  ├─ 带外：真实 4xx/5xx HTTP 应答（状态不归一）
  │     ├─ observer.OutbandGatewayObserver（只记日志）
  │     ├─ observer.py::ExchangeRecorder.failed → gateway_status.attach_outband_failure（挂载体，非流式与自有流）
  │     └─ wire_client.py::WireClient._inner_get_response → gateway_status.attach.install_stream_failure_hook
  │           （挂载体，建流即失败的流；v2 §十三增补，2026-12-16）
  ▼
码表与判定：gateway_status/codes.py::verdict_for
  （两层码表 + S00R 前缀统一重试规则 + 透明码 + 未知码数值退化）
  ▼
carrier：GatewayFailure（unified_code / err_code / trace_id / retryable）挂在异常上
  ▼
分类：foundation/errors/classify.py::classify_error（carrier.retryable 覆盖钩子；owner_terminal 否决）
  ▼
重试：kernel wire 重试车道（预算 N、固定退避表、特殊路径、两条硬性不重发规则）
  ▼
事实：foundation/errors/facts.py::failure_facts → FailureFacts.unified_code
  ▼
出口：TUI（追码 + 上游文案优先）、ACP（errorCode 三通道）、日志（双卷带码）
  ▼
桌面端（agent_studio_new）：读 errorCode，零改动对接
```

---

## 一、网关错误帧入口

### 1.1 流内：`stream_error` 尾帧与 `queue_rejected` 拒绝帧

网关在 HTTP 200 的 SSE 流里以错误帧下发失败（`event:stream_error` 尾帧、`event:queue_rejected`
排队拒绝帧）。OpenAI SDK 把任何带 `error` 键的流内事件抛成裸 `openai.APIError`，其 `body` 就是
错误对象（`gateway_status/translate.py` 模块 docstring）。识别入口是
`src/chrys/service/aixcoding/gateway_status/translate.py::translate_gateway_failure`，由
`src/chrys/service/aixcoding/llm_queue/queue_frames.py::guard_queue_frames` 在流的异常路径上先调
（凡网关失败先翻译、其余异常原样上抛）。

帧的取码顺序（`translate.py::_code_of`）：

| 顺序 | 字段 | 形态 | 接受范围 |
|---|---|---|---|
| 1 | `error_code` | v2 帧的 8 位码字段（含 `S00UM…`/`S00UN…` 透明码） | 任意非空 `S00…` 串或码表已知名（2026-12-08 与其他客户端商定；规范 6.4 表头的 `llm_code` 视为笔误，不读） |
| 2 | `err_code` | v1 帧的旧码字段 | 任意非空字符串（未知码也能按数值退化识别，不会漏） |
| 3 | `code` | 排队拒绝帧保留给旧客户端的旧名槽位 | 仅当命中网关码表旧名（`KNOWN_ERR_CODES`） |

- `code` 字段的双重角色：v2 帧里它是**数字**统一状态码（`translate.py::_status_of`，只认
  100–599 整数）；排队拒绝帧里它是**字符串**旧名。仅出现数字 `code` 绝不触发网关翻译
  （其他厂商的流内错误也用数字 code，翻译必须保持网关作用域）。
- `message` 取网关中文文案原文，未给时兜底 `网关请求失败（<码>）`；`traceId` 有则入载体。
- 翻译成功即包装为 `ProviderResponseError`（kind 与 retryable 来自码表裁决）并挂 carrier，同时写
  detail 日志（见 §5.5）。

### 1.2 带外：真实 4xx/5xx HTTP 应答（状态不归一）

> **口径更正（相对 v3 草稿）**：网关**非流式 HTTP 状态不归一为 500**。最终实现与责任人口径：
> 不归一，iCode 收到的就是真实 4xx/5xx 并按现状透传（见 `llm-status-code-v2/design.md` §C 与
> §六.4；`gateway_status/attach.py` 模块 docstring 明言"非流式 500 是目标契约而非当前行为"）。

非流式请求被拒或流式入口校验被拒时，网关直接以真实 HTTP 4xx/5xx 应答，OpenAI SDK 抛
`APIStatusError`。这一路补两件事，都不改响应与分类本身：

1. **观察（只读日志）**：`gateway_status/outband.py::OutbandGatewayObserver` 是进程级 HTTP 策略
   （`gateway_status/__init__.py::install_outband_observer` 注册，装于
   `src/chrys/app/aixcoding/startup/tasks.py`），在 `before_response_body` 里对 ≥400 的响应体做
   契约识别——契约 B（`JsonResult`：`success=false` + 数字 `code`）或契约 A（`error.code` 命中
   网关码）——只写 detail 日志，永远返回 `None`（观察不得改变一次调用）。
2. **挂载体（供出口与分类钩子）**：`gateway_status/attach.py::attach_outband_failure` 在
   `src/chrys/service/llm/observer.py::ExchangeRecorder.failed` 的最前面被调（在 `_owned` 守卫
   **之前**，非自有 trace 也要拿到 carrier；已有 carrier 不覆盖——流内已挂过的更具体裁决优先）。
   取码来源：
   - 响应头 `x-csas-status-code`，含规范示例里的容错拼写 `x-csas-staus-code`
     （`gateway_status/outband.py::header_code`，两拼写都读，值须符合码形状）；
   - 契约 A 响应体的 `error.code` 或顶层 `code`（`attach.py::_body_code`）：8 位码按形状采信；
     旧名只在 body 带网关契约特征（顶层数值 `code` 在 HTTP 区间，或 `error.traceId` 存在）时采信，
     避免别家 provider 的 `error.code`（如 `NETWORK_ERROR`）被当网关码；
   - `traceId` 从契约 A 的 `error.traceId` / 顶层取（`attach.py::_trace_id`）。
   然后以 `verdict_for(code, 真实状态)` 计算裁决并挂 `GatewayFailure`；旧名经
   `codes.py::unified_code_of` 反查补 `unified_code`。
   **码形状**：固定族 `S00` + 两个大写域字母 + 三位数字；`S00UM…`（模型错误码）与
   `S00UN…`（三位 HTTP 状态）按前缀。仅以 `S00` 开头而形状不符的串（`S00`、`S00abc`、
   `S00QQ0010` 等）不识别、不挂载体。
3. **流式建流失败（v2 §十三增补，2026-12-16）**：流在建流阶段死于真实 4xx/5xx（第一个 SSE 帧之前）时
   不经过 `failed()`——主 agent 的 trace 由 loop 持有（`owned=False`），observer 只为自有流挂 cleanup
   hook。补挂点在 `src/chrys/service/llm/wire_client.py::WireClient._inner_get_response` 流出口（三协议
   唯一公共处，`AIxCoding gateway status v2` marker）：lazy 调
   `gateway_status/attach.py::install_stream_failure_hook` 为每个流挂 cleanup hook；kernel 在失败 pull
   的 `_stream_error` 置位期间同步执行 cleanup hooks（上游 response validation 同一契约），hook 读到
   非空即调 `attach_outband_failure`（幂等，带内已挂的不覆盖）。不依赖 trace 存在，也不触碰 trace
   所有权；安装与 hook 全链路吞错（hook 抛错会被 kernel 以 teardown error 顶替原异常）。非流式的
   无 trace 调用仍不挂（v2 §13.8 非目标）。

### 1.3 排队帧：位置 / 放行 / 拒绝

`queue_frames.py::queue_position` 识别位置帧（`position`/`queueSize` 额外字段、无模型输出）与放行帧
（`status=RUNNING`），二者被流守卫吸收并上报前端；拒绝帧走 §1.1 的翻译路径，先以
`QueueStatus(rejected=…, raw=网关原始 body)` 通知前端，再把翻译后的异常抛给 wire 重试车道。
`QUEUE_FULL` 与 `QUEUE_TIMEOUT` 的拒绝在抛错前就通知（"收到即推送"裁决，design v1.9 A3）；
`QUEUE_CANCELLED`（用户取消）不通知。

---

## 二、码表与翻译

码表唯一事实源：`src/chrys/service/aixcoding/gateway_status/codes.py`。

### 2.1 两层码表结构（见 llm-status-code-v2/design.md §A）

| 层 | 结构 | 内容 | 语义 |
|---|---|---|---|
| 统一层 `_BY_UNIFIED` | `_Spec(unified, status, kind, retryable, legacy)`，共 **44 行** | 8 位 `S00…` 码：规范域 RA(4)/UP(4)/QB(14 含 QB999)/RP(5) + 兼容别名域 QA(4)/QP(5)/QB001–004、006、011 | 权威现行码表；**行内 `retryable` 是 v2 前旧判定，仅存档**（见 §2.2） |
| 冻结层 `_V1_VERDICTS` | `旧名 → (status, kind, retryable)`，共 **20 行** | v1 旧 errCode（`QUEUE_FULL`…） | 旧格式帧必须与 8 位码出现前逐字节同判定，**不受统一前缀规则影响** |

域字母含义：`RA` 网关业务校验（现行规范域）；`UP` 模型调用失败（现行规范域）；`QB` 网关系统级
失败；`RP` 鉴权校验（现行规范域）；`QA`/`QP` 已废弃规范域的兼容别名；`QQ` 排队。
`S00QB007`（`CLIENT_STOP`）**已由服务端移除**，码表行保留为兼容别名，并在统一重试规则里
作为终态例外（2026-12-11 裁决，见 design.md）。

### 2.2 统一重试规则：`S00R` 系列与停止/取消两类码不重试，其余 `S00…` 全可重试

裁决出处：责任人 2026-12-10 确认、2026-12-11 增补终态例外，见 `llm-status-code-v2/design.md` §A。

- 实现：`codes.py::_unified_retryable` —— 命中 `_TERMINAL_UNIFIED_CODES`（`S00QB007`、`S00QQ004`）
  则 `False`，否则 `not code.startswith("S00R")`。
  即**第 4 位域字母为 `R` 的码（RA、RP 两个域）与用户主动停止/取消的两个码终态不重试；其余一切
  `S00…` 码（含未来新增的未知码、透明码）一律可重试**。
- 生效位置：`codes.py::verdict_for` 出口——凡 8 位码（表内精确行、透明码、未知码）的裁决，
  `retryable` 一律取 `_unified_retryable`，**码表行内置 retryable 被统一规则覆盖**（行值只是
  v2 前旧判定）。因此旧表标"否"的排队重复/超时、鉴权别名域（QP）、请求非法别名域（QA）、
  `NETWORK_ERROR`/`CANCEL_FAILED` 等，现在**都是可重试**；排队取消（`S00QQ004`）与
  `CLIENT_STOP`（`S00QB007`）保持不重试（详见 §4.5.1）。
  唯一的重试语义变更就是这条前缀规则（design.md §七）。
- 边界：统一规则只作用于 `S00…` 码；**v1 旧名帧保持 `_V1_VERDICTS` 冻结判定**，不适用前缀规则。
- `kind` 与数值状态不被该规则覆盖：`kind` 仍取码表行；帧内自带的数字状态优先于行内状态
  （`verdict_for`：`status` 非 None 时以帧内为准）。

`verdict_for(err_code, status)` 的完整优先级：`S00…` 精确行 → `S00UM`/`S00UN` 透明前缀 →
`_V1_VERDICTS` 旧名 → 数值退化（`foundation/errors/provider.py::status_kind`）。

### 2.3 透明码 UM / UN（不可穷举，只按前缀判）

尾部是模型自有错误码（UM）或 nginx 状态（UN），无法枚举（`codes.py::_transparent_verdict`）：

| 前缀 | 数值 | kind | retryable | providerCode |
|---|---|---|---|---|
| `S00UM…` | 502 | server_error | 是 | `STREAM_DATA_ERROR` |
| `S00UN504` | 408 | request_rejected | 是 | `STREAM_GATEWAY_TIMEOUT` |
| `S00UN…`（其他尾部） | 502 | server_error | 是 | `STREAM_DATA_ERROR` |

### 2.4 未知码数值退化 + 日志兜底

码表未来新增而客户端未收录的 8 位码（`codes.py::is_unknown_unified_code`）：

- `unified_code` 取码本身（缺口在出口与日志保持可见）；
- `kind` 按帧内数字状态退化（`status_kind`）；无数字状态时 kind 为空；
- `retryable` 按 §2.2 前缀规则（**不**按状态终态集判——未知非 R 码即便数值是 4xx 也重试）；
- `translate.py` / `attach.py` 对未知码**单独记一条 detail 日志**（`网关未知状态码：code=… status=…`），
  归码缺口可被运维发现（design.md §F；尽快归码是运维建议，代码不阻断）。

码表外的非 `S00` 字符串码：kind 按数值退化，retryable 按
`codes.py::_FINAL_KINDS`（额度/溢出/载荷/鉴权/请求拒绝/内容过滤六类终态不重试，其余可重试）；
无数字状态时保守可重试。

### 2.5 旧名 → 8 位码反向映射

`codes.py::unified_code_of`：旧 errCode 反查 8 位码（共享旧名的分裂场景以**码表首个规范行**胜出，
如 `INVALID_REQUEST → S00RA001`）。排队通知、日志双码等需要"新旧码同值"的地方都经它取码
（`translate.py::unified_code_of_body` 是帧体上的便捷版：`error_code`/`err_code`/`code` 三槽位里
扫第一个 `S00…` 串）。

---

## 三、carrier 与分类

### 3.1 GatewayFailure 载体

`gateway_status/carrier.py`：`GatewayFailure(status, err_code, trace_id, unified_code, retryable)`
挂在异常的 `aixcoding_gateway_failure` 属性上（`carrier.py::CARRIER_ATTRIBUTE`、`attach`/`read`）。
`foundation` 层不得 import service 定制包（分层约束），所以分类与事实读取都是鸭子类型 +
类型守卫 + 全吞错；两端以行为锚定测试钉住同名属性。

- `status`：规范数值统一状态（ACP `httpStatus`）；`err_code`：旧 errCode（ACP `providerCode`，
  8 位码场景无旧名时为空）；`unified_code`：8 位码（ACP `errorCode`）；`trace_id`：网关 traceId
  （ACP `requestId`）；`retryable`：给分类钩子的裁决（无裁决时 None）。
- 流内翻译（§1.1）与带外挂载（§1.2）写入同一个 `verdict.retryable`。

### 3.2 判定链与显式裁决

`foundation/errors/classify.py::classify_error` 的 transient 判定顺序：异常显式裁决
（`ProviderResponseError.explicit_retryable`，流内翻译即此形态，最高优先）→ 结构化 verdict →
确定性否决（网络确定性失败 / `_NON_RETRYABLE_KINDS` / 带内终态码否决
`_names_a_final_in_band_failure`）→ 2xx 带内 `stream_error_retryable` → legacy 三层兜底
（`foundation/errors/_legacy.py::is_transient`）。

### 3.3 retryable 覆盖钩子（上游 1 点）

`classify.py` 在 transient 计算完成后读 `signal.source` 上 carrier 的 `retryable`（bool 类型守卫、
全吞错，不 import 定制包、不含网关语义——见 `llm-status-code-v2/design.md` §C.3，定制点
`gateway-retryable-override`），非 None 即覆盖。带外 4xx/5xx 的 kind 保持状态判定，重试判定由此
按统一前缀规则生效。

### 3.4 owner_terminal 生命周期否决

最终 `retryable = transient and not owner_terminal`（`classify.py`）：`LastWordsGenerationError`、
`TerminalResponseValidationError` 等属主已终局的失败（`_legacy.py::_OWNER_TERMINAL_TYPE_NAMES`）
不受网关码表规则影响，仍然终态。

---

## 四、重试机制

> 本节判定链为：网关码 → `verdict_for`（§2.2 统一规则）→ `ProviderResponseError(explicit_retryable=…)`
> / carrier 覆盖钩子 → `classify_error` → wire 重试车道。逐码明细已按**最终统一规则**重刷；
> 旧稿把 `S00QB007/QB008/QQ002/QQ003/QQ004/QQ006` 等一概列为"不重试"的口径已作废；
> 2026-12-11 起其中 `S00QB007` 与 `S00QQ004`（用户主动停止/取消）恢复为终态例外，其余按统一规则重试。

### 4.1 预算（次数）

| 场景 | 重试次数 N | 说明 |
|---|---|---|
| 交互会话（TUI 主对话/子智能体/workflow 节点） | 10 | `CHRYS_MAX_TRANSIENT_RETRIES` 可配，上限 50（默认值与上限：`foundation/config/settings.py`；退避表：`foundation/retry.py::TRANSIENT_RETRY_BACKOFF_SECONDS`） |
| headless（`icode run`/workflow run）与 ACP | 18 | 同上 |

主对话本地存储路径的一次"逻辑调用"提供方请求总数上限约 3N+4：N 次流式尝试之外，停滞兜底的
非流式请求携带全新 N，上下文溢出与空白响应各追加 1 次预算外重发（§4.3）。

### 4.2 固定退避表（不读 Retry-After）

第 n 次重试等待：3s / 7s / 15s / 30s / 60s / 120s / 240s / 600s（第 8 次起恒 600s封顶）。
定义于 `foundation/retry.py::TRANSIENT_RETRY_BACKOFF_SECONDS`；主对话、子智能体、workflow 节点
共用；`Retry-After` 响应头不参与等待计算。车道载体：kernel
`kernel/loop.py::WireRetryPolicy`（主对话原地逐次）与 `orchestration/invoker/attempts.py`
（整轮 `StreamRetryLoop`，服务侧存储路径）；流停滞单次尝试 300s 无新 chunk 判停
（`orchestration/engine/run/bindings.py::_DEFAULT_STREAM_ATTEMPT_TIMEOUT`）。

### 4.3 特殊路径（一次性重发，不占 N）

| 路径 | 行为 | 边界 |
|---|---|---|
| 上下文溢出 | 先压缩历史再原地重发 **1 次**（`RetryMode.CONTEXT_OVERFLOW`，枚举在 `foundation/trajectory/event_types.py`） | 第二次溢出即终止；服务商声明窗口更小、续传 token 存活、有未提交的副作用托管调用时不重发 |
| 空白响应 | 原地重发 **1 次**（`RetryMode.VALIDATION`） | 被校验拒绝的响应不再重采样（终态） |
| Anthropic thinking 绑定拒绝 | 适配器内去掉重放 thinking 重发 **1 次** | 不产生重试事件 |
| 流停滞耗尽 N | 主对话（本地存储）与 workflow 节点：**1 次**非流式请求、全新 N；服务侧存储：**1 次**非流式尝试、无新预算 | 子智能体停滞耗尽直接失败，无非流式兜底 |

### 4.4 两条硬性不重发规则

1. **答案已展示不重发**：答案文本一旦到达前端，任何通道（wire 重试、停滞兜底、溢出/空白重发）
   都不再重发该请求，保留已展示文本并上报错误。
2. **提交点不可回滚**：每个已应答的工具结果槽位（含参数非法、未知工具、失败结果）都是不可撤销
   提交；有副作用或安全性未知的托管调用阻塞重放（活的续传 token 使其成为轮询除外）。

另加一条生命周期否决（§3.4）：`owner_terminal` 失败即使网关码可重试也不重试。

### 4.5 逐码重试明细（按最终统一规则重刷）

通用约定：「现行重试 = 是」的行，重试次数均为 N（交互 10 / headless 18，上限 50），等待按 §4.2
退避表。每行均受 §4.3/§4.4 的通用否决约束（答案已展示、提交点、owner_terminal 优先）。

#### 4.5.1 网关 8 位码全表（44 行，`error_code` 字段）

"旧行 retryable"是码表行内存档的 v2 前判定；**实际生效的是"现行重试"列（`_unified_retryable`）**。

| 8 位码 | 数值 | kind | 旧行 retryable | 现行重试 | providerCode（旧名） | 说明 |
|---|---|---|---|---|---|---|
| **RA 域（网关业务校验，`S00R` 前缀 → 终态）** |||||||
| S00RA001 | 422 | request_rejected | 否 | **否** | INVALID_REQUEST | 规范域规范行 |
| S00RA002 | 422 | request_rejected | 否 | **否** | — | |
| S00RA003 | 422 | request_rejected | 否 | **否** | — | |
| S00RA004 | 404 | request_rejected | 否 | **否** | INVALID_MODEL | 规范 3.2 写 400，实现保持 404（design 已知偏差待裁决） |
| **UP 域（模型调用失败，规范行）** |||||||
| S00UP001 | 408 | request_rejected | 是 | 是 | UPSTREAM_TIMEOUT | |
| S00UP002 | 502 | server_error | 是 | 是 | UPSTREAM_ERROR | |
| S00UP003 | 408 | request_rejected | 是 | 是 | UPSTREAM_STREAM_TIMEOUT | |
| S00UP004 | 502 | server_error | 是 | 是 | UPSTREAM_STREAM_ERROR | |
| **QB 域（网关系统级）** |||||||
| S00QB001 | 408 | request_rejected | 是 | 是 | UPSTREAM_TIMEOUT | QB001–004/006 为 UP 规范行的兼容别名 |
| S00QB002 | 502 | server_error | 是 | 是 | UPSTREAM_ERROR | 同上 |
| S00QB003 | 408 | request_rejected | 是 | 是 | UPSTREAM_STREAM_TIMEOUT | 同上 |
| S00QB004 | 502 | server_error | 是 | 是 | UPSTREAM_STREAM_ERROR | 同上 |
| S00QB005 | 408 | request_rejected | 是 | 是 | EMITTER_TIMEOUT | |
| S00QB006 | 408 | request_rejected | 是 | 是 | MODEL_TIME_OUT | QB006 亦为兼容别名 |
| S00QB007 | 418 | request_rejected | 否 | **否** | CLIENT_STOP | 用户主动停止：终态例外（2026-12-11）；服务端已移除该场景，行保留为兼容别名 |
| S00QB008 | 499 | connection_lost | 否 | **是** | NETWORK_ERROR | 统一规则覆盖旧"否" |
| S00QB009 | 500 | server_error | 否 | **是** | CANCEL_FAILED | /cancel 自身失败；统一规则覆盖旧"否" |
| S00QB010 | 408 | request_rejected | 是 | 是 | MSG_SYSTEM_EXCEPTION_TIMEOUT | |
| S00QB999 | 500 | server_error | 是 | 是 | MSG_BIZ_EXCEPTION_PREFIX | 业务异常兜底，规范行（新收录） |
| S00QB011 | 500 | server_error | 否 | **是** | MSG_BIZ_EXCEPTION_PREFIX | 已被 QB999 取代，保留兼容别名；统一规则覆盖旧"否" |
| S00QB012 | 429 | rate_limited | 是 | 是 | — | QPS/RPM 限流，无旧名 |
| S00QB013 | 429 | rate_limited | 是 | 是 | — | 同上 |
| **RP 域（鉴权校验，`S00R` 前缀 → 终态）** |||||||
| S00RP001 | 403 | auth_failed | 否 | **否** | MODEL_PERMISSION_DENIED | 规范域规范行 |
| S00RP002 | 403 | auth_failed | 否 | **否** | URL_PERMISSION_DENIED | |
| S00RP003 | 403 | auth_failed | 否 | **否** | MODEL_TIME_WINDOW_VIOLATION | |
| S00RP004 | 403 | auth_failed | 否 | **否** | BLACKLIST_REJECT | |
| S00RP005 | 403 | auth_failed | 否 | **否** | API_ACCESS_DENIED | |
| **QA 域（业务校验别名，非 R → 全可重试）** |||||||
| S00QA001 | 422 | request_rejected | 否 | **是** | INVALID_REQUEST | |
| S00QA002 | 422 | request_rejected | 否 | **是** | — | |
| S00QA003 | 422 | request_rejected | 否 | **是** | — | |
| S00QA004 | 404 | request_rejected | 否 | **是** | INVALID_MODEL | |
| **QP 域（鉴权别名，非 R → 全可重试）** |||||||
| S00QP001 | 403 | auth_failed | 否 | **是** | MODEL_PERMISSION_DENIED | |
| S00QP002 | 403 | auth_failed | 否 | **是** | URL_PERMISSION_DENIED | |
| S00QP003 | 403 | auth_failed | 否 | **是** | MODEL_TIME_WINDOW_VIOLATION | |
| S00QP004 | 403 | auth_failed | 否 | **是** | BLACKLIST_REJECT | |
| S00QP005 | 403 | auth_failed | 否 | **是** | API_ACCESS_DENIED | |
| **QQ 域（排队）** |||||||
| S00QQ001 | 429 | rate_limited | 是 | 是 | QUEUE_FULL | 队列腾出槽位即可成功 |
| S00QQ002 | 408 | request_rejected | 否 | **是** | QUEUE_TIMEOUT | 统一规则覆盖旧"否" |
| S00QQ003 | 409 | request_rejected | 否 | **是** | QUEUE_DUPLICATE | 同上 |
| S00QQ004 | 409 | request_rejected | 否 | **否** | QUEUE_CANCELLED | 用户主动取消：终态例外（2026-12-11） |
| S00QQ005 | 502 | server_error | 是 | 是 | QUEUE_CONTINUATION_ERROR | 规范"未归码"，暂定 502；统一规则下可重试（design 已裁决，非开放项） |
| S00QQ006 | 409 | request_rejected | 否 | **是** | REQUEST_ALREADY_RUNNING | 统一规则覆盖旧"否" |
| S00QQ007 | 404 | request_rejected | 否 | **是** | REQUEST_NOT_FOUND | 同上 |
| S00QQ008 | 400 | request_rejected | 否 | **是** | INVALID_REQUEST | 排队阶段请求非法 |

透明码（动态值，只按前缀）：`S00UM…` → 502/是；`S00UN504` → 408/是；`S00UN…` 其他 → 502/是
（§2.3）。

> **重试口径备注**：所有"现行重试"为**是**的行由 `codes.py::_unified_retryable`（非 `S00R` 即
> 可重试）在 `verdict_for` 出口判定，与旧行值无关；这是 2026-12-10 确认的显式规则，旧稿的逐行
> "不重试"判定（QB007/QB008/QB009/QB011/QA 全系/QP 全系/QQ002–004/QQ006/QQ007/QQ008）均已作废。
> 实际是否重试还受 §4.3/§4.4 通用否决约束。

#### 4.5.2 v1 旧码表（`err_code` 字段，冻结判定，不适用统一规则）

8 位码列是 `codes.py::unified_code_of` 的展示映射；「—」表示无对应表行。

| 旧码 | 数值 | 8 位码映射 | 重试（冻结） | 不重试原因 | 建议 |
|---|---|---|---|---|---|
| QUEUE_FULL | 429 | S00QQ001 | 是 | — | 是 |
| QUEUE_TIMEOUT | 408 | S00QQ002 | 否 | 排队预算已耗尽 | 否；高峰后手动重发 |
| QUEUE_DUPLICATE | 409 | S00QQ003 | 否 | 重复提交 | 否；排查重复来源 |
| QUEUE_CANCELLED | 409 | S00QQ004 | 否 | 用户已取消 | 否 |
| INVALID_MODEL | 404 | S00RA004 | 否 | 模型配置错误 | 否；修配置 |
| MODEL_PERMISSION_DENIED | 403 | S00RP001 | 否 | 鉴权限制 | 否；修权限 |
| MODEL_TIME_WINDOW_VIOLATION | 403 | S00RP003 | 否 | 时间窗限制 | 否；窗口开放后重试 |
| UPSTREAM_NON_2XX | 502 | — | 是 | — | 是 |
| UPSTREAM_GATEWAY_ERROR | 502 | — | 是 | — | 是 |
| UPSTREAM_GATEWAY_TIMEOUT | 408 | — | 是 | — | 是 |
| UPSTREAM_TIMEOUT | 408 | S00UP001 | 是 | — | 是 |
| UPSTREAM_ERROR | 502 | S00UP002 | 是 | — | 是 |
| STREAM_GATEWAY_TIMEOUT | 408 | — | 是 | — | 是 |
| STREAM_DATA_ERROR | 502 | — | 是 | — | 是 |
| UPSTREAM_STREAM_TIMEOUT | 408 | S00UP003 | 是 | — | 是 |
| UPSTREAM_STREAM_ERROR | 502 | S00UP004 | 是 | — | 是 |
| EMITTER_TIMEOUT | 408 | S00QB005 | 是 | — | 是 |
| MODEL_TIME_OUT | 408 | S00QB006 | 是 | — | 是 |
| CLIENT_STOP | 418 | S00QB007 | 否 | 用户主动停止 | 否 |
| NETWORK_ERROR | 499 | S00QB008 | 否 | 客户端侧断开（冻结） | 否；恢复网络后手动重发 |

#### 4.5.3 码表外未知码兜底

| 输入形态 | kind | 重试 | 说明 |
|---|---|---|---|
| 未知 `S00…` 码 + 帧带数字状态 | `status_kind(数值)` | **按前缀规则**：`S00R` 开头否，其余（含 4xx 数值）是 | 未知码**不**按状态终态集判（统一规则优先）；单独记"网关未知状态码"日志，建议尽快归码 |
| 未知 `S00…` 码 + 无数字状态 | 无 | 按前缀规则 | 同上 |
| `code`/`err_code` 为码表外非 `S00` 字符串 | 有数值时 `status_kind`；无数值时无 | 有数值：六类终态 kind（额度/溢出/载荷/鉴权/请求拒绝/内容过滤）否、其余是；无数值：是 | 不经网关翻译语义，走分类器既有路径 |

#### 4.5.4 非网关 HTTP 状态表（普通服务商，无 `S00` 码署名）

按分类器既有判定（本次批次未改动；legacy 可重试集合
`foundation/errors/_legacy.py::RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504, 529}`）：

| HTTP 状态/形态 | 重试 | 不重试原因 | 建议 |
|---|---|---|---|
| 429 | 是（N + 退避表） | — | 是 |
| 500 / 502 / 503 / 504 | 是 | — | 是 |
| 529（服务商过载） | 是 | — | 是 |
| 401 / 403（鉴权） | 否 | 密钥/权限错误，重试无法修复 | 否；修凭证或权限 |
| 402（配额/欠费） | 否（例外：携带 Retry-After 的进行中预算限制按限流可重试，上游既有判定） | 配额耗尽 | 否；充值或提额 |
| 400 / 404 / 409 / 422（请求拒绝） | 否 | 请求参数/资源确定性问题 | 否；修正请求 |
| 408 | 否 | 状态层面未知 408 保守视为请求拒绝（design 裁决）；SDK 读超时（`APITimeoutError`）另走连接类可重试路径 | 否；确认语义后归码 |
| 413（载荷过大） | 否 | 载荷超限 | 否 |
| 内容过滤类 code/类型 | 否 | 审核拒绝，重试结果相同 | 否；调整输入 |
| 连接失败 / 读超时（非 HTTP 状态） | 是 | DNS 域名不存在仅当本进程内首跳（代理或目标）曾应答才重试 | 是 |
| 上下文溢出（各状态携带溢出语义） | 走 §4.3 专用路径：压缩后 1 次重发 | 第二次溢出终止 | — |

---

## 五、事实与出口

### 5.1 FailureFacts 与 failure_facts

`foundation/models/failures.py::FailureFacts` 增 `unified_code` 字段（8 位码，`errorCode` 的来源）。
`foundation/errors/facts.py::failure_facts` 在 `from_model_service` 时从异常上的 carrier 读出
`status` / `err_code` / `trace_id` / `unified_code`（各自类型守卫、全吞错），与分类结果
（kind、`retryable`=分类器 transient）合成事实。

### 5.2 ACP `errorCode`（三通道同源）

`src/chrys/app/acp/errors.py::failure_fields` 是唯一装配点，三个通道共用、自动同步：
`_chrys/error` 事件、`_chrys/retry_attempt` 重试通知（无 `retryable`，另带
`turnId`/`attempt`/`maxAttempts`/`delaySeconds`/`scope`）、`session/prompt`（与 `session/retry`）
失败响应。字段集与在场规则：

| 字段 | 来源 | 在场规则 |
|---|---|---|
| `errorCode`（新增） | `FailureFacts.unified_code`（8 位码） | 块被 `err_code or unified_code` 打开时，码长 ≤16 才发 |
| `httpStatus` | 统一数值状态 | 100–599 整数才发 |
| `providerCode` | 网关旧 errCode | 非空且 ≤64 才发 |
| `requestId` | 网关 traceId | 非空且 ≤128 才发（超长丢弃，绝不截断成对不上账的 id） |

- 打开条件是"**任一**码在场"：只有 8 位码没有旧名的场景（如 S00QB012/013、S00QA002/003）也会
  发出 `errorCode`；旧名在场则 `providerCode` 照旧，旧客户端所见逐字不变。
- `hint` 保持分类模板（2026-12-08 选项二裁决，见 design.md §D）：
  `display.py::hint_ref` + `errors.py::english_hint`——展示消息已是上游原文时，hint 回落该 kind
  模板说明"意味着什么"；`message`/`hint` 不因追码改变，追码只在 TUI（§5.4）。
- 排队通知通道的 `errorCode`：`src/chrys/app/aixcoding/acp/queue_notify.py::queue_status_payload`
  对拒绝帧按网关原始 body **逐字透传**，再以
  `gateway_status/translate.py::unified_code_of_body` 从 raw 提取 8 位码补 `errorCode`；拒绝帧
  不去重（终态只发一次）；网关自身字段透传在后、可覆盖本地补的 `status` 兜底。

### 5.3 `providerCode` 不变

`providerCode` 继续携带旧 errCode（`QUEUE_FULL`…），8 位码只以 `errorCode` 并列出现，旧客户端
读取零变化（`codes.py` 中 `_Spec.legacy` 与 `GatewayVerdict.err_code` 的分工；无旧名的码该字段
缺席而非占位）。

### 5.4 TUI：上游文案优先展示 + 追码 `(S00…)`

- **上游文案优先**（通用，不限状态码；2026-12-08 裁决，见 design.md §E）：
  `foundation/errors/display.py::describe_error` 在空白响应之后、类别模板之前插入优先分支——
  凡模型服务失败且 `ProviderSignal.message` 非空白，展示 `error.kind.provider_text`（原文绑定，
  截断护栏 500 字符）；**三例外集**
  `display.py::_PROVIDER_TEXT_KEEPS_TEMPLATE = {CONTEXT_OVERFLOW, CONTENT_FILTERED, STREAM_TRUNCATED}`
  保留类别模板（窗口值提示 / 本地化原因 / iCode 自己的截断事实）。
- **追码**（2026-12-09 裁决⑥，定制点 `llm-status-code-v2:tui-error-shows-unified-code`）：
  `src/chrys/service/aixcoding/gateway_status/tui_copy.py::append_unified_code`（定制包；上游
  `event_handlers.py::_render_display_with_hint` 只留一行调用）在 `unified_code` 非空且
  尚未包含于文案时，给 UI 文案末尾追加 `(S00…)`，如 `模型排队已满，请稍后重试(S00QQ001)`。
  生效于错误展示、重试提示、子 Agent 暂停消息的渲染路径（`_render_display_with_hint` 及各
  展示调用点）；**ACP 与日志不走此路径**（仅 UI 文案）。
- **排队横幅互斥**：`event_handlers.py::on_queue_status` 先经
  `gateway_status/__init__.py::retryable_rejection` 判定——可重试拒绝（含码表未收录但非 R 的
  统一码）说明重试后的请求没有再排队：清掉过期排队横幅与取消按钮、**保留重试卡**（避免闪烁）；
  不可重试拒绝或位置/放行帧则结束重试等待（`drop_retry_note`），由排队提示接管。

### 5.5 日志双卷带码

| 卷 | logger | 内容 |
|---|---|---|
| 主卷（用户可见） | `aixcoding.llm_queue`（`queue_frames.py`） | 排队拒绝行保持旧措辞、括号内追码（`_code_label` 新旧同显）：`模型排队已取消（<码>）`、`模型排队被拒绝（<码>）：…`；其余网关失败行 `网关统一状态码失败：code=<8位> errCode=<旧名|-> retryable=<bool>`（主卷 + detail 双写） |
| detail 卷（技术） | `aixcoding.detail.gateway_status`（translate/attach/outband）、`aixcoding.detail.llm_queue`（queue_frames/queue_notify） | 流内识别行（status/code/errCode/traceId/message≤500）、带外挂载行、带外观察行、未知码行、排队帧 recv→forward 时间线（`queue_timestamp`） |

未知 `S00…` 码两卷都有独立行（§2.4）；消息预览一律 500 字符封顶。

---

## 六、桌面端对接（agent_studio_new，零改动对接）

> 口径更正（相对 v3 草稿 §1 表）：**网关非流式 HTTP 状态 = 真实 4xx/5xx 透传，无"统一 500 归一"**。
> 另按最终实现，带外网关失败现在也会经 carrier 携带 `httpStatus`/`providerCode`（v2 design §七
> 已记录"非流式场景新增 providerCode"）。

### 6.1 三类失败的 ACP JSON 前后对照

**场景一：流式排队满（S00QQ001，429）**——`session/prompt` 失败响应 `error.data`：

```json
{
  "code": "executor_error",
  "message": "模型排队已满，请稍后重试",
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "errorCode": "S00QQ001",
  "requestId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
}
```

相对之前只多 **`errorCode`**；`retryable: true` 是 iCode 的语义参考，桌面重试按钮按落桶结果的
registry 默认决定（`data.retryable` 桌面现版不消费）。

**场景二：后端非流式 403（S00QP001）**——网关真实 HTTP 403，响应头带 8 位码：

```json
{
  "code": "executor_error",
  "message": "Error code: 403 - 您没有该模型的访问权限",
  "kind": "auth_failed",
  "retryable": true,
  "statusCode": 403,
  "hint": "The API key is invalid or lacks access. Check the API key in the model profile.",
  "httpStatus": 403,
  "providerCode": "MODEL_PERMISSION_DENIED",
  "errorCode": "S00QP001"
}
```

`statusCode`/`httpStatus` 都是真实数值 403（**不是**"归一 500"）；`message` 前缀里的数字同理。
该场景此前无结构化网关字段，现在按 carrier 在场规则补齐（`requestId` 有 traceId 才出现）。
`S00QP001` 第 4 位是 `Q`，属 QP 兼容别名域而非 `S00R` 前缀 → 按统一规则 `retryable=true`；
终态例外只有 `S00QB007`、`S00QQ004`（§2.2）。同一 `providerCode` 的 v1 旧名帧仍按
`_V1_VERDICTS` 冻结判定为 `false`，两种帧的判定互不覆盖。

**场景三：本地失败（未抵达网关）**——模型地址不可用、DNS/代理失败等，无任何网关码，
字段集与此前完全相同（无 `errorCode`）：

```json
{
  "code": "executor_error",
  "message": "模型服务地址不可用：...",
  "kind": "invalid_endpoint",
  "retryable": false,
  "statusCode": null,
  "hint": "The service address is invalid. Check the base URL in the model profile."
}
```

**判据速查**：有 `errorCode`（或 `providerCode`）= 网关来源失败；本地失败三字段全缺。
动态码：`errorCode` 以 `S00UM`（模型侧报错，502）或 `S00UN`（前置网关错误 502 / 尾部 504 → 408）
开头，后缀不固定、不穷举，文案一律取 `message`。

### 6.2 `_queue_status` 排队帧

位置帧 / 放行帧不变；拒绝帧只多 `errorCode`（与失败通道同值）：

```json
{"sessionId":"<sessionId>","requestId":"<本次 HTTP 尝试 id>","status":"QUEUE_FULL","code":"QUEUE_FULL","errorCode":"S00QQ001","message":"模型排队已满，请稍后重试","traceId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"}
```

网关原始字段逐字透传（`status`/`code` 保持旧词，`err_code`/`error_code` 可能同时出现、任选其一）；
规则不变：同一 `(requestId, position)` 只发一次、拒绝帧不去重、`chrys/turn_started` 重置；
`requestId` 是 iCode 每次 HTTP 尝试的 id，网关 traceId 在 `traceId` 字段，不要混淆。

### 6.3 `errorCode` 取值表（与 `codes.py` 逐一核对后的全量）

| 场景 | `errorCode` | 数值（statusCode/httpStatus） |
|---|---|---|
| 请求非法（如 `model` 为空） | `S00RA001`（别名 `S00QA001`） | 422 |
| 未找到生效模型配置 | `S00RA002`（别名 `S00QA002`） | 422 |
| 存在重复生效的模型配置 | `S00RA003`（别名 `S00QA003`） | 422 |
| 模型未配置或不存在 | `S00RA004`（别名 `S00QA004`） | **404**（实现保持 404；规范 3.2 写 400，偏差待裁决） |
| 上游请求超时 | `S00UP001`（别名 `S00QB001`） | 408 |
| 上游服务调用失败 | `S00UP002`（别名 `S00QB002`） | 502 |
| 上游流式请求超时 | `S00UP003`（别名 `S00QB003`） | 408 |
| 上游流式请求失败 | `S00UP004`（别名 `S00QB004`） | 502 |
| 发送端超时 | `S00QB005` | 408 |
| 模型推理超时 | `S00QB006` | 408 |
| 客户端主动停止 | `S00QB007` | 418（**服务端已移除该场景**） |
| 客户端网络异常断开 | `S00QB008` | 499 |
| 取消失败 | `S00QB009` | 500 |
| 系统异常（上游响应超时兜底） | `S00QB010` | 408 |
| 业务异常兜底 | `S00QB999`（别名 `S00QB011`） | 500 |
| QPS / RPM 限流 | `S00QB012` / `S00QB013` | 429（无旧名，`providerCode` 缺席） |
| 无模型/路径权限、时段外、黑名单、API 准入拒绝 | `S00RP001`~`S00RP005`（别名 `S00QP001`~`S00QP005`） | 403 |
| 排队已满 | `S00QQ001` | 429 |
| 排队等待超时 | `S00QQ002` | 408 |
| 相同 `request_id` 重复 / 排队被取消 | `S00QQ003` / `S00QQ004` | 409 |
| 排队后调用大模型失败 | `S00QQ005` | **502**（规范未归码，实现暂定 502；v3 草稿"statusCode 为空"口径作废） |
| 请求已在运行 | `S00QQ006` | 409 |
| 请求不存在 | `S00QQ007` | 404 |
| 排队阶段请求非法 | `S00QQ008` | 400 |
| 模型侧报错 | **`S00UM…`**（动态） | 502 |
| 模型前置网关错误 / 超时 | **`S00UN…`**（动态；尾部 `504` → 408） | 502 / 408 |

覆盖核对结论：8 位码 **44 行全部列出**（RA 4 + UP 4 + QB 14（含 QB999）+ RP 5 + QA 4 + QP 5 +
QQ 8），另加 UM/UN 两个动态前缀族；与 `codes.py::_GATEWAY_FAILURES` 逐一一致。
相对 v3 草稿新增：RA 域 4 行、UP 域 4 行、QB009、QB999（及 QB011 别名改标）、RP 域 5 行、
QQ006/QQ007/QQ008；更正：S00QQ005 → 502、S00RA004/S00QA004 → 404。

### 6.4 桌面端必做 / 不要做

**必做**

1. 读取新增的 `errorCode`：除本地失败外都可能出现；用于精确展示、日志上报与问题定位。
2. 保留原有分支：`providerCode` / `httpStatus` / `statusCode` 的值与判定逻辑都不改；
   未知 `errorCode` 时按原有字段兜底，不丢弃失败。
3. 排队拒绝帧读 `errorCode`，与失败通道对齐；`status` / `code` 不必改。
4. 动态码按前缀兜底：`S00UM` / `S00UN` 单独处理。

**不要做**

1. 不要从 `errorCode` 解析数字——它与 `statusCode` 没有一一换算关系（同一数值可对应多条码）。
2. 不要因为 `errorCode` 不认识就丢弃整条失败。
3. 不要把 `_queue_status.requestId` 当网关 `traceId`。
4. 不要消费 `data.retryable` 决定重试按钮——按落桶结果的 registry 默认。

---

## 七、代码位置索引与验证入口

### 7.1 环节 → 代码位置对照表

| 环节 | 位置 |
|---|---|
| 码表（两层、统一重试规则、透明码、未知码退化、旧名反查） | `src/chrys/service/aixcoding/gateway_status/codes.py`（`_GATEWAY_FAILURES`、`_BY_UNIFIED`、`_V1_VERDICTS`、`verdict_for`、`_unified_retryable`、`_transparent_verdict`、`is_unknown_unified_code`、`unified_code_of`、`KNOWN_ERR_CODES`） |
| 流内帧识别与翻译 | `src/chrys/service/aixcoding/gateway_status/translate.py`（`translate_gateway_failure`、`gateway_node`（沿显式异常链选节点，§八）、`_gateway_body`、`unified_code_of_body`、`_code_of`、`_status_of`） |
| 带外挂载体 | `src/chrys/service/aixcoding/gateway_status/attach.py`（`attach_outband_failure`、`_body_code`、`_trace_id`；沿显式异常链取节点并同时挂顶层，§八） |
| 带外观察（只读日志）与响应头取码 | `src/chrys/service/aixcoding/gateway_status/outband.py`（`OutbandGatewayObserver`、`header_code`） |
| carrier | `src/chrys/service/aixcoding/gateway_status/carrier.py`（`GatewayFailure`、`CARRIER_ATTRIBUTE`、`attach`、`read`） |
| 包导出与排队拒绝重试判定 | `src/chrys/service/aixcoding/gateway_status/__init__.py`（`retryable_rejection`、`install_outband_observer`） |
| 流内接线（帧守卫、拒绝通知、双卷日志） | `src/chrys/service/aixcoding/llm_queue/queue_frames.py`（`guard_queue_frames`、`queue_position`、`terminal_queue_rejection`、`_code_label`、`_failure_codes`、`QueueStatus`；字段读取经 `_reading_node` / `_field` 取同一网关节点，§八） |
| 排队取消侧通道 | `src/chrys/service/aixcoding/llm_queue/queue_cancel.py`（`QueueRequestTracker`、`CANCEL_PATH`） |
| 带外挂载钩子（上游 1 点） | `src/chrys/service/llm/observer.py::ExchangeRecorder.failed`（定制点 `outband-carrier-attach`） |
| 流式建流失败挂载钩子（上游 1 点，v2 §十三） | `src/chrys/service/llm/wire_client.py::WireClient._inner_get_response`（定制点 `stream-outband-carrier-attach`）→ `attach.py::install_stream_failure_hook` |
| 分类与 retryable 覆盖钩子（上游 1 点） | `src/chrys/foundation/errors/classify.py::classify_error`（定制点 `gateway-retryable-override`）；legacy 兜底 `src/chrys/foundation/errors/_legacy.py`（`RETRYABLE_STATUS_CODES`、`is_transient`、`is_owner_terminal`） |
| 事实 | `src/chrys/foundation/errors/facts.py::failure_facts`；字段 `src/chrys/foundation/models/failures.py::FailureFacts.unified_code` |
| ACP 出口 | `src/chrys/app/acp/errors.py::failure_fields`（`errorCode`/`httpStatus`/`providerCode`/`requestId`）、`english_hint`（hint 保模板） |
| ACP 排队通知 | `src/chrys/app/aixcoding/acp/queue_notify.py::queue_status_payload`（逐字透传 + `errorCode`）、`confirm_queue_status` |
| TUI 追码与展示 | `src/chrys/service/aixcoding/gateway_status/tui_copy.py::append_unified_code`、`src/chrys/app/tui/screens/main/event_handlers.py`（`_render_display_with_hint`、`on_queue_status`） |
| 上游文案优先与三例外集 | `src/chrys/foundation/errors/display.py`（`describe_error`、`_PROVIDER_TEXT`、`_PROVIDER_TEXT_KEEPS_TEMPLATE`、`hint_ref`） |
| 重试常量与车道 | `src/chrys/foundation/retry.py::TRANSIENT_RETRY_BACKOFF_SECONDS`；`src/chrys/foundation/config/settings.py`（N 默认 10/18、上限 50）；`src/chrys/kernel/loop.py::WireRetryPolicy`；`src/chrys/orchestration/invoker/attempts.py`；停滞 300s `src/chrys/orchestration/engine/run/bindings.py::_DEFAULT_STREAM_ATTEMPT_TIMEOUT`；`RetryMode` 枚举 `src/chrys/foundation/trajectory/event_types.py::RetryMode` |
| 观察器安装 | `src/chrys/app/aixcoding/startup/tasks.py`（`install_outband_observer()`） |
| 裁决记录 | `aixcoding/docs/batches/llm-status-code-v2/design.md`（码表两层 §A、统一重试规则、R2 表、假设与风险）；v1 批次 `aixcoding/docs/batches/llm-status-code-adaptation/design.md` |

### 7.2 验证入口

```bash
# 定制点登记对账（CI 门禁；R2 行数漂移在此暴露）
uv run python aixcoding/tools/gen_customizations.py --strict

# 智能回归（默认验证入口；--paths 带上本次改动文件）
uv run python scripts/chrys_test.py --smart
```

行为锚定测试按 `llm-status-code-v2/design.md` §八落位（码表全表断言、流内三形态、
非流式 carrier 全链、展示、ACP、TUI、回归）；i18n 目录与 oracle 夹具随
`error.kind.provider_text` 同批更新（R2 清单见 design.md）。

---

## 八、包装异常链读取（2026-12-15 现状增补）

> 现状说明：LLM 客户端（`service/llm/chat_completions/client.py`、`service/llm/openai_responses/client.py`）
> 在 `_service_error` 里把 SDK 失败包进 `ChatClientException`，内层 SDK 异常保留在 `__cause__`
> 与 `args[1]`（`inner_exception`）。因此**网关字段只在被包装后的显式链内层**，
> 任何只读顶层异常字段的读取点在包装下都会失明。本节列出三个已按显式链读取的环节。
> 现状边界：当前生产接线里 `guard_queue_frames` 位于 `updates()` 的包装之下，流内识别与排队帧收到的是
> **裸 SDK 异常**，只有带外 `observer.py::ExchangeRecorder.failed`（`05121b96`）处于包装之上；
> 流内与排队两处因此是**防御性同源补全**（方案见 `llm-status-code-v2/design.md` §十二）。
> 需求与验收见 `llm-status-code-v2/requirements.md` §8；用例见 `llm-status-code-v2/test-plan.md` T23–T33。

### 8.1 读取口径：流内与排队帧集中选**一个**网关节点

- 遍历实现统一复用 `foundation/errors/_walk.py::iter_explicit_graph`（前序；`__cause__`、`args` 中的异常、
  异常组成员；**不读 `__context__`**；遇到自身带 HTTP 响应状态的节点后不再向下）。
- 节点选择集中在 `gateway_status/translate.py::gateway_node(exc)`：沿显式链取**第一个"body 命名了网关码"**的节点；
  单个节点的属性异常逐节点吞掉（`_body_attr`），整条链无法遍历时返回 `None`（R9 降级，调用方保持既有路径）。
  流内识别与排队帧字段读取都从它取节点，**不各自遍历**，因此翻译、carrier 与排队通知不可能描述两个不同的 body。
  带外的 `attach`（`05121b96`）不经 `gateway_node`：它按"响应头或 body 码"独立选节点（带外才需要读响应头），
  现网包装形态下与 `gateway_node` 指向同一内层节点。
- 包装不得放宽识别门槛：`_code_of` / `_body_code` 的网关码门槛与畸形码过滤照旧，
  只带数字 `code`、别家 provider 的 `error.code` 在包装下同样不翻译、不挂载体。
- 链上没有任何网关节点时，排队帧读**顶层异常本身**（与改动前一致，除 `_exception_summary` 的 `status_code` 类型收紧外）。

| 环节 | 位置 | 包装下的读取方式 |
|---|---|---|
| 流内识别与翻译 | `gateway_status/translate.py::translate_gateway_failure` → `gateway_node(exc)` + `_gateway_body(exc)` | 取 `gateway_node` 选中节点的 body 走原码表裁决；返回的新 `ProviderResponseError` 顶层挂 carrier（`attach(error, failure)`） |
| 带外挂载体（`05121b96`） | `gateway_status/attach.py::attach_outband_failure` | 沿显式链取第一个带网关码（响应头或 body）的节点 `_failure_for(node)`，carrier **同时挂在该节点与顶层异常**上：分类器从 `signal.source`（内层 SDK 异常）读覆盖，`failure_facts` 从顶层读事实，两侧都有码 |
| 排队帧字段 | `llm_queue/queue_frames.py` → `_reading_node(exc)`（`gateway_node` 命中则读该节点，否则读 `exc`）+ `_field(exc, name, accept)`；`_string_field` / `_body_dict` / `_trace_id` / `_exception_summary` 全部改用它 | 只读**这一个节点**的 `code` / `message` / `status_code` / `body`；拒绝通知的 `rejected` / `reject_message` / `trace_id` / `raw`、`terminal_queue_rejection` 的终态判定、双卷日志摘要随之在包装下保持与未包装一致 |

### 8.2 已知边界与诊断口径

- **早期停止**：`iter_explicit_graph` 遇到自身带 HTTP 响应状态（`status_code` / `response.status_code`）的节点后不再向下，
  若某个包装复制了这两个属性之一，其下的网关 body 读不到且**无日志**（`test-plan.md` T32 钉住现状）。
  当前 `ChatClientException` 只有 `args=(message, inner)`，不触发。
- **诊断混合来源**：`_exception_summary` 的 `type` 仍是外层类名，而 `status_code` / `code` / `message` / `body`
  取读取节点，仅影响 detail 卷日志。
- **门槛可达面**：`_code_of` 对 `err_code` 接受任意非空串是既有规则；链扫描把该规则的可达面扩大到内层节点，未新增规则。
- **选择盲区（PR #183 复审 finding-1）**：`gateway_node` 只认 body 中的网关码；带外 contract B 仅靠响应头
  `x-csas-status-code` 带码、body 不命名网关码时，`_reading_node` 回落到顶层包装异常，`body` / `message` /
  `trace_id` 均为 `None`。当前守卫收到裸 SDK 异常，盲区不可达；属防御性补全自身的边界，非现网缺陷。
- **头/body 码冲突（PR #183 复审 finding-3，既有行为）**：响应头与 body 命名不同码时，`attach` 以响应头优先、
  `translate` 以 body 优先，两者 carrier 可不同（如头 `S00RA003`/终态 vs body `S00UP001`/可重试）。
  R2-1 已声明两者口径独立；不在本批次修复。

### 8.3 不受影响的下游环节（读对象不变）

- `foundation/errors/facts.py::failure_facts` 仍只读**顶层**异常的 carrier —— 带外路径由 `attach_outband_failure`
  把 carrier 挂到顶层兜住；流内路径的 `ProviderResponseError` 自身就是顶层异常。
- `foundation/errors/classify.py` 的 `retryable` 覆盖钩子读 `signal.source` 上的 carrier ——
  `provider_signal` 本就沿显式链选取 SDK 形态节点，包装下指向内层 SDK 异常，carrier 已挂在其上。
- `app/acp/errors.py::failure_fields`、TUI `append_unified_code`、ACP 排队通知 `queue_status_payload`
  只消费事实 / 帧数据，不直接读异常字段。

*本文为活文档：只描述 `llm-status-code` 分支的已实现现状，不构成对任何后续改动的承诺；
与设计裁决的出入以 `llm-status-code-v2/design.md` 为准。*
