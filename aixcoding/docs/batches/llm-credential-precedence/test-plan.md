# 测试计划：自定义模型凭据的内网网关优先级（llm-credential-precedence）

> 活文档（R10，不签认）；方案变更时同步更新。方案 = 路线 A（HTTP 拦截层，零上游改动）。

## 一、凭据优先级（`credential_policy.apply_credential_policy`）

| # | 场景 | 预期 | 落点 |
|---|---|---|---|
| T1 | 内网 host + 有 `authorization` + 有 `token` | `token` 值 == 去掉 `Bearer ` 后的裸 key（断言**不以 `Bearer ` 开头**，与登录 token 同形，见 design §0.12）；`authorization` 不变；detail `token来源=api-key` | `aixcoding/tests/` 单测（构造 `httpx.Request`） |
| T2 | 内网 host + 有 `authorization` + 无 `token`（未登录） | 照常发送：`token` 值 == 裸 key，不抛错（2026-12-16 调整：未登录不设限制） | 同上 |
| T3 | 内网 host + 无 `authorization` + 有 `token`（服务端 profile） | 原样：`token` = 登录值 | 同上 |
| T4 | 内网 host + 无 `authorization` + 无 `token` | 原样（交给网关 401） | 同上 |
| T5 | 公网 host + 有 `authorization` + 无 `token`（BYOK 未登录） | 原样，不改写 | 同上 |
| T6 | 公网 host + 有 `authorization` + 有 `token` | 原样，不改写 | 同上 |
| T7 | `authorization` 为其他 scheme / 空值 | 视为无 key，原样；另含小写 `bearer <key>` 仍能剥离出裸 key（scheme 大小写不敏感） | 同上 |
| T8 | `token` 已在 `chat_options.extra_headers` 由用户写死 | 内网 + 有 auth 时仍被替换为 `api_key`（登录值/静态值都让位） | 同上 |
| T9 | Anthropic provider：内网 host + 仅带 `x-api-key`（无 `authorization`）+ 有/无 `token` | `token` 值 == `x-api-key` 裸值；`x-api-key` 不变；公网 Anthropic 不改写；`authorization` 与 `x-api-key` 并存时以 Bearer 值优先；非 Bearer `authorization` 不回退 `x-api-key` | `test_credential_policy.py`（单测 + hook 集成） |

## 二、内网判定（`is_internal_gateway`）

| # | 输入 | 预期 |
|---|---|---|
| I1 | 当前 tier 的 auth/data 主机（`82.187.34.98`、`81.89.182.150`） | True |
| I2 | catalog 主机（跟随 `[model_catalog].base_url` / tier） | True |
| I3 | update 主机（`resolve_check_base()`） | True |
| I4 | `localhost` / `127.0.0.1` / `::1`（含端口） | True |
| I5 | `api.openai.com`、`openrouter.ai` 等公网 host | False |
| I6 | `AIXCODING_AUTH_SERVER_URL` 覆盖为自定义 host 后，该 host | True |
| I7 | 非法/空 URL、无 host | False（降级不抛） |

## 三、钩子集成（`hooks.build_http_hooks` + `installer`）

| # | 场景 | 预期 |
|---|---|---|
| H1 | `httpx.MockTransport` 走真实 `build_http_hooks`：内网 + auth + token | MockTransport 收到的 `token` == key |
| H2 | 同上：内网 + auth、无 token（未登录） | 请求照常发出，MockTransport 收到的 `token` == key（2026-12-16 调整） |
| H3 | 公网 profile | 头不被改写 |
| H4 | 钩子顺序 | 凭据改写发生在 `raw_http_log` 之前，日志记录最终头（`test_raw_log_composition.py::test_raw_log_records_credential_rewritten_token`） |
| H5 | `allow_headers`/`Block` 既有策略路径 | 不回归：`Block` 仍拦截请求不触达 transport（`test_credential_policy.py::test_hook_existing_block_policy_still_blocks_with_credential_policy`）；`allow_headers` 既有策略路径由 `test_block.py` / 策略单测覆盖 |

## 四、降级（R9：元数据失败绝不打断模型调用）

| # | 场景 | 预期 |
|---|---|---|
| D1 | `is_internal_gateway` 内部抛错 | 放行（视为外部），detail 记一次 |
| D2 | `authorization` 解析异常 | 放行，detail 记一次 |
| D3 | 本模块任何路径 | 不抛阻断错误（2026-12-16 调整：去掉未登录限制） |

## 必跑命令

```sh
uv run pytest aixcoding/tests -m "not integration and not gc_calibration"
uv run python aixcoding/tools/verify.py --smart --paths <改动文件>
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_aixcoding_cli HEAD)"   # 期望无 diff
uv run python aixcoding/tools/check_docs.py --closure
```

## 证据要求

- R7：每条"通过"附实际命令与摘要；头值断言一律打码（`sk-***` 或长度+哈希前缀）。
- 上游 `tests/service/llm` 基线不得回归（本批零上游改动，跑一次确认未受影响）。
