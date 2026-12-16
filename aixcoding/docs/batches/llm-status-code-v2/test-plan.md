# 测试计划：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

- 责任人：李海潮
- 状态：草案
- 确认日期：
- 确认意见：

> 行为锚定原则（DEVELOPMENT.md §5）：断言真实行为，禁止 mock 设计依赖的锚点
> （`describe_error` / `failure_facts` / `failure_fields` / `translate_gateway_failure` / `on_error`）。
> 全部落在 `aixcoding/tests/`；既有 `llm-status-code-adaptation` 用例必须保持绿。

## 覆盖矩阵（design 行为 → 用例）

| # | design 位置 | 行为 | 用例（文件::用例） | 断言要点 |
|---|---|---|---|---|
| T1 | §A 码表 | `S00…` 精确码 → 旧名 / 数值 / kind / 可重试 | `llm/test_gateway_status_v2.py::test_unified_codes_map_to_legacy_verdicts` | 全表逐条；R 域 False，其他 S00 True；`S00QQ001` → `QUEUE_FULL` / 429 / `RATE_LIMITED` / True |
| T2 | §A 前缀 | `S00UM…` / `S00UN…` 不穷举 | `…::test_transparent_prefixes` | `S00UM1001` → 502/`SERVER_ERROR`/True；`S00UN504` → 408/`REQUEST_REJECTED`/True；`S00UN502` → 502 |
| T3 | §A 退化 | 未知 `S00…` 按数值退化且记日志，重试按前缀覆盖 | `…::test_unknown_unified_code_degrades_to_status` | 未知 R False；未知非 R True；kind 取自数值；日志含该码 |
| T4 | §B 流内 | `error_code` / `err_code` 都能识别 | `…::test_frame_field_spellings` | 两种拼写结果相同；`llm_code` 按已裁决方案不兼容 |
| T5 | §B 兼容 | 旧形态行为不变 | `…::test_legacy_frame_shapes_unchanged` | 只带旧名 / 只带数字 `code` / 无码：kind、可重试与今天一致 |
| T6 | §C 带外 | 从响应头与契约 A 取码 | `…::test_outband_reads_status_header_and_contract_a` | 头 `x-csas-status-code`、兼容拼写 `x-csas-staus-code`、`error.code` 三条路径 |
| T7 | §C 挂载 | 带外失败挂 carrier（含真实状态/旧名/新码/traceId/retryable） | `…::test_outband_attach_from_exception` | 真实 `APIStatusError` + 头；`facts.providerCode == QUEUE_FULL`、`errorCode == S00QQ001`、`retryable == True` |
| T8 | §C 不覆盖 | 已有 carrier 不被覆盖 | `…::test_attach_does_not_overwrite` | 先挂后挂一次，保留首个 |
| T9 | §E 展示 | 上游文案优先（网关） | `llm/test_gateway_display_v2.py::test_gateway_message_beats_template` | 渲染结果 == 网关 message；中英 renderer 各一次 |
| T10 | §E 展示 | 上游文案优先（**非网关**） | `…::test_provider_message_beats_template` | OpenAI 式 429 + `error.message` → 原文 |
| T11 | §E 回退 | 上游没给文案时仍用模板 | `…::test_no_message_falls_back_to_template` | 仍是 `error.kind.rate_limited` 文案 |
| T12 | §E 重试通知 | 重试横幅同样走原文 | `…::test_retry_notice_uses_provider_text` | `display_fields(retry_notice=True)` |
| T13 | §E 护栏 | 超长文案截断 500 字符 | `…::test_long_provider_text_is_capped` | 长度上限 + 省略号 |
| T14 | §D ACP | 新增 `errorCode`，旧字段逐字不变 | `aixcoding/tests/llm/test_gateway_status_v2.py::test_error_code_added_beside_provider_code` | `providerCode`/`httpStatus`/`kind`/`retryable`/`hint` 与基线相同 |
| T15 | §D 缺席 | 旧形态无 `errorCode` | `aixcoding/tests/llm/test_gateway_status_v2.py::test_error_code_absent_without_carrier` | 字段不出现在 dict 或为 None |
| T16 | §E TUI | UI 追码只作用于 TUI | `tests/app/tui/screens/main/test_error_display.py::test_turn_error_appends_unified_code_to_ui_only` | 真实 `on_error`；聊天/状态栏带 `(S00…)` |
| T17 | §E TUI | display 与 raw 不同时保留两行 | `tests/app/tui/screens/main/test_error_display.py::test_a_turn_error_says_what_went_wrong_then_the_raw_text` | 真实 `on_error` + 录制 presenter |
| T18 | 回归 | 既有批次用例全绿 | `llm/test_gateway_status.py`、`llm/test_model_queue_frames.py` | 旧形态断言不做改动，保持通过 |
| T19 | §A/§C 重试 | R 前缀统一不重试，其他 S00 统一重试 | `llm/test_gateway_status_v2.py::test_retryable_prefix_policy` | `S00RA001`/`S00RP001`/未知 `S00RZ999` False；`S00QQ002`/未知非 R True |
| T20 | §C 分类钩子 | 带外 carrier 的 retryable 驱动真实分类与事实字段 | `llm/test_gateway_status_v2.py::test_outband_retryable_override_reaches_classifier` | `classify_error().retryable`、`failure_facts().retryable`、ACP `retryable` 一致；R False、非 R True |
| T21 | §C 分类钩子 | 非 bool 与异常 carrier 不覆盖原判定 | `…::test_classifier_ignores_invalid_retryable_override` | `1` / `"true"` / 属性读取异常均保持钩子前判定 |
| T22 | §A 码表 | 权威已知码与兼容别名全表逐行断言 | `…::test_unified_codes_map_to_legacy_verdicts` | 覆盖全部 RA/RP、QA/QP 别名、QB（含 QB999）、QQ、UP001–004 行的旧名/数值/kind/retryable |
| T23 | §C 带外（`05121b96`） | `ChatClientException` 包装下带外 carrier 仍挂顶层与内层节点 | `llm/test_gateway_status_v2.py::test_exchange_recorder_failed_attaches_through_chat_client_wrapper` | `ExchangeRecorder.failed()` 驱动；`classify_error` 覆盖、`failure_facts`、ACP `errorCode`、TUI 追码一致 |
| T24 | §8.1 流内（2026-12-15 增补） | 包装异常下流内识别与翻译 | `llm/test_gateway_status_v2.py::test_translate_gateway_failure_through_chat_client_wrapper` | `ChatClientException(inner_exception=…)` + `__cause__`；翻译结果的 `code`/`kind`/`retryable`/message、carrier 五字段、`failure_facts` 与未包装一致 |
| T25 | §8.1 排队帧（2026-12-15 增补） | 包装异常下排队拒绝仍翻译并按原码通知前端 | `llm/test_model_queue_frames.py::test_queue_rejection_translates_through_chat_client_wrapper` | `QUEUE_FULL` 包装后仍得可重试 `ProviderResponseError`；拒绝通知的 `rejected`/`reject_message`/`trace_id`/`raw` 与未包装一致 |
| T26 | §8.1 排队帧（2026-12-15 增补） | 包装异常下终态排队拒绝仍被识别 | `llm/test_model_queue_frames.py::test_terminal_queue_rejection_reads_through_chat_client_wrapper` | `QUEUE_TIMEOUT` 包装后仍得终态 `ProviderResponseError`（`retryable=False`、网关原文 message） |
| T27 | §8.1 流内门槛（2026-12-15 增补） | 包装不得放宽识别门槛 | `llm/test_gateway_status_v2.py::test_wrapped_non_gateway_body_is_not_translated` | 包装内层只带数字码（带 `traceId`）时 `translate_gateway_failure` 返回 `None` |
| T28 | §8.1 排队帧门槛（2026-12-15 增补） | 包装不得把非网关失败变成排队拒绝 | `llm/test_model_queue_frames.py::test_wrapped_non_queue_error_still_passes_through_the_guard_unchanged` | 包装内层 `server_error` 时守卫原样抛出**包装对象本身** |
| T29 | §8.1 节点同源（2026-12-15 增补） | 多节点链上只读**一个**网关节点 | `llm/test_model_queue_frames.py::test_guard_reads_one_gateway_node_on_a_multi_node_chain` | 外层非网关 body + `__cause__` 内层网关 body：翻译、carrier 与拒绝通知的 `rejected`/`reject_message`/`trace_id`/`raw` 全部取内层 |
| T30 | §8.1 遍历兜底（2026-12-15 增补） | 单个属性抛异常的节点被跳过 | `llm/test_model_queue_frames.py::test_a_node_whose_body_attribute_raises_is_skipped` | 外层 `body` 属性抛异常时仍翻译内层网关失败并按内层通知 |
| T31 | §8.1 遍历兜底（2026-12-15 增补） | 链无法遍历时不得顶替原始失败 | `llm/test_model_queue_frames.py::test_an_unwalkable_chain_leaves_the_failure_unchanged` | 外层 `status_code` 属性抛异常时守卫原样抛出**原异常对象**（不产生新异常） |
| T32 | §8.1 已知边界（2026-12-15 增补） | 节点自带 HTTP 状态时不再下钻 | `llm/test_gateway_status_v2.py::test_a_node_with_its_own_http_status_is_not_descended` | 外层带 `status_code` 时 `translate_gateway_failure` 返回 `None`（钉住 `iter_explicit_graph` 语义） |
| T33 | §8.1 门槛可达面（minor-5 裁决：补；确认意见⑪ 已签认，2026-12-15 已实施） | 链上内层 `err_code` 码表外非空串仍按既有宽松规则识别 | `llm/test_gateway_status_v2.py::test_wrapped_inner_legacy_err_code_is_still_a_gateway_failure` | 外层非网关 body + 内层 `{"err_code": "WHATEVER_UNKNOWN", "code": 502, …}`：翻译结果与**未包装同 body** 的 `code`/`kind`/`retryable`/carrier 五字段逐字段一致（仅锚定现状，不放宽也不收紧） |
| T34 | §9.3 流式建流 HTTP 401 经 wire 出口追码（2026-12-16 方案切换） | 无 trace 的裸客户端流建流失败仍挂 carrier、TUI 追码 | `llm/test_gateway_status_v2.py::test_stream_open_http_401_carries_the_gateway_code_without_a_trace` | 真实 `APIStatusError` → `ChatClientException` → 真实 `ResponseStream`（生成器抛错）→ 真实 `WireClient._inner_get_response`（无 observer）：冒出的异常带 carrier、`failure_facts().unified_code == "S00RA003"`、追码文本含 `(S00RA003)` |
| T35 | §9.3 loop 下传 trace 的流失败不关闭 trace | carrier 挂上但不碰 loop 持有的 trace | `llm/test_gateway_status_v2.py::test_stream_failure_with_a_loop_owned_trace_attaches_without_closing_it` | 经真实 `WireCallObserver` + 下传 `ExchangeTrace`（non-owned）：carrier 在场，sink 仅 STARTED 一个 marker（`finished` / `abandon` 均不发生） |
| T36 | §9.3 owned（side-call）流失败仍关闭 exchange | observer.py 回退后 owned 行为保持上游原状，与网关 hook 共存 | `llm/test_gateway_status_v2.py::test_stream_failure_owned_side_call_still_closes_its_exchange` | side-call 作用域（owned）流失败：sink 记 STARTED + FINISHED(`ExchangeOutcome.ERROR`)、异常带 carrier |
| T37 | §9.3 带内 carrier 不被覆盖 | 流路径挂载遵守「已有不覆盖」 | `llm/test_gateway_status_v2.py::test_stream_failure_keeps_an_in_band_carrier` | 异常预挂带内 carrier 后经流路径挂载：`read(exc)` 仍返回**原 carrier 对象**（同一性断言） |
| T38 | §13.9 副作用：流式失败 retryable 跟随 carrier | R 域覆盖可重试状态、非 R 覆盖终态，带 `__cause__` | `llm/test_gateway_status_v2.py::test_stream_failure_retryable_follows_carrier` | 参数化两例（`S00RP001`/503→False，`S00UM1001`/400→True）：无 carrier 时基线判定相反；经 wire 出口挂 carrier 后 `classify_error().retryable` / `transient`、`failure_facts().retryable`、ACP `retryable` / `errorCode` 逐字段跟随 |
| T39 | §13.8 非流式守卫（2026-12-16 方案切换新增） | hook 只对流注册，非流对象为空操作 | `llm/test_gateway_status_v2.py::test_the_stream_hook_ignores_non_stream_objects` | `install_stream_failure_hook` 传入非 `ResponseStream`（object/None/str）不注册、不抛 |
| T40 | §13.8 非目标现状锚定（2026-12-16 方案切换新增） | 裸客户端非流式失败不挂 carrier（非流式仍走 `failed()`，无 recorder 则不挂） | `llm/test_gateway_status_v2.py::test_a_failing_non_stream_response_stays_unhooked` | 裸客户端非流式失败：异常原样冒出，`read(exc) is None`（isinstance 守卫不把 awaitable 当流） |
| T41 | §13.3 成功流锚定（2026-12-16 评审 minor-2 采纳） | hook 挂载不改变成功流的 finalize | `llm/test_gateway_status_v2.py::test_a_succeeding_stream_flows_through_the_hook_unchanged` | 成功流（单 update + `from_updates` finalizer）经 wire 出口消费：`get_final_response()` 文本逐字不变（不挂 carrier 由 `_stream_error` 为空结构性保证） |

## requirements 验收 → 用例映射

| 验收条目 | 覆盖用例 |
|---|---|
| §6.1 流内 8 位码 kind 不变、重试按前缀规则、日志有码 | T1–T5、T19、T3 日志断言 |
| §6.2 带外状态沿用真实值、`errorCode` 新码、重试按同一规则 | T6–T8、T14、T20 |
| §6.3 旧形态逐字段一致 | T5、T15、T18 |
| §6.4 ACP 只多 `errorCode` | T14、T15 |
| §6.5 上游无文案时展示不变 | T11 |
| §6.6 上游有文案时展示原文、终态卡单行 | T9、T10、T12、T16 |
| §8.2.1 包装下流内识别/翻译/carrier/事实一致 | T24 |
| §8.2.2 包装下排队拒绝通知与终态识别一致 | T25、T26 |
| §8.2.3 未包装行为零变化 | T18 及 `aixcoding/tests/llm` 全套件（286 例基线） |
| §8.1.3 包装不放宽识别门槛 | T27、T28 |
| §8.1.2 读取节点同源、单节点属性异常不遮蔽、链不可遍历不顶替原异常 | T29、T30、T31 |
| §8.1.2 已知边界（自带 HTTP 状态的节点不下钻） | T32 |
| §8.1.3 门槛可达面（`err_code` 宽松规则在链上不变） | T33 |
| §9.3 流式建流 HTTP 401 经 wire 出口追码（无 trace 裸客户端） | T34 |
| §9.3 loop 下传 trace 的流失败不关闭/abandon trace | T35 |
| §9.3 owned（side-call）流失败仍以 ERROR 关闭 exchange | T36 |
| §9.3 带内 carrier 不被流路径挂载覆盖 | T37 |
| §9.3 副作用（design §13.9）：retryable / ACP errorCode 跟随 carrier | T38 |
| §13.8 非流式守卫（hook 只认 ResponseStream） | T39 |
| §13.8 非目标现状（裸客户端非流式失败不挂） | T40 |
| §13.3 成功流经 hook 原样 finalize | T41 |

> 覆盖边界（PR #183 复审 finding-4，仅记录）：T26 覆盖的是**经 `translate`** 的终态识别；
> `terminal_queue_rejection` 的独立路径（不经 `translate`，仅靠异常 `.code` 属性、无 body）在包装下
> 改动前后都读不到码，本批次未覆盖、未修改。

## 门禁

- `uv run python aixcoding/tools/verify.py --smart --paths <changed>`（默认验证）
- `uv run ruff check …` / `ruff format --check …` / `ty check` 三平台
- `uv run python aixcoding/tools/gen_customizations.py --strict`（登记行与 marker 对账）
- i18n 目录再生成后 `check_docs.py`
