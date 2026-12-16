# 设计：自定义模型凭据的内网网关优先级（llm-credential-precedence）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-16
- 确认意见：

> 2026-12-14 初版（AI 起草，待责任人签认）；同日按责任人裁决改为**路线 A（HTTP 拦截层，
> 零上游改动）**。本文档是需求 `requirements.md` 的方案落点；
> **方案签认前不得改任何源码**（DEVELOPMENT.md §4 铁律）。

## 0. 前置事实（2026-12-14 实证 + 责任人确认）

1. **内网网关用 `Bearer` 认证**（责任人 2026-12-14 确认）。网关同时识别 `token` 与
   `Authorization` 两个头，并存时优先 `token`。因此 `token` 头在场时的值是实际凭据。
2. **`api_key` 只进 SDK 凭据头**：`clients.py:482` 解析 →
   `:530-538` 传入 `_build_client_stack` → `:565` `sdk_kwargs["api_key"]` → OpenAI 兼容 SDK
   生成 `Authorization: Bearer`（实测报文：`authorization: Bearer 12123`，`token: 未发送`）；
   Anthropic SDK 改为裸 `x-api-key: <api_key>` 且**不发 `Authorization`**（2026-12-16 评审实证）。
3. **空白 key 时 SDK 不发凭据头**（实测：`authorization = None`，
   `'authorization' in headers == False`；keyless 批次 `clients.py:396-398` 用
   `_empty_openai_api_key_provider` 返回 `""`）。所以**"请求带 `Authorization: Bearer`
   或 `x-api-key`" ⇔ "该 profile 填了 key"**，hook 层无需回读 profile；两者同时存在时以
   `Authorization: Bearer` 为准。
4. **未登录时 `token` 头不发送**：`login_token_header_value()` 返回 `""`
   （`auth/__init__.py:69-83`）。所以**"请求带 `token`" ⇔ "当前有登录态"**。
5. **全仓唯一写 `token` 头的位置**：`src/chrys/service/llm/wire_client.py:161-162`
   （`if login_token: headers["token"] = login_token`），取值函数
   `src/chrys/kernel/aixcoding/auth/__init__.py:69`（定制路径）。
6. **`stamp()` 先合并 `chat_options.extra_headers`，再用登录值覆盖 `token`**
   （`wire_client.py:144-149` 与 :161-162）；`token` 不在 chrys-managed 名单内，
   故静态 `token` 会被登录值压掉。要翻转优先级必须在其**之后**动手，即 HTTP 拦截层。
7. **`api_key` 必须是字符串**：`loader.py:224-226`，`api_key: 12123` 直接 `ModelProfileLoadError`（实测）。
8. **本地 mock 不校验凭据**：`aixcoding/mock/model_catalog/server.py:411-427` 的
   `/v1/chat/completions` 一律 200，仅记脱敏日志——本地看不出差异。
9. **profile 共存**：`18ac293f`（2026-11-17）引入 `synced_from_server` 标记；
   服务端文件无 `api_key`，自定义文件可有。共存只解决"文件存活"。
10. **已有零 R2 的 HTTP 拦截层**：`src/chrys/service/aixcoding/llm_call_interception/`
    - `installer.py:21 install_http_interception()` monkey-patch 上游
      `_build_profile_http_client`（`installer.py:83` `setattr`），**不改上游文件**；
    - `hooks.py:26-28` 的 httpx `request` 钩子在发送前执行，**已能改请求头**
      （`client_headers.py:60-67 stamp_client_headers` 即此机制）；
    - `installer.py:33-46` 把该钩子排在 `raw_http_log` 之前，日志记录的是最终头；
    - 每个入口都会安装：`app/cli/app.py:186` `main()` → `aixcoding_startup()`
      → `_install_gateway_outband_observer()`（`app/aixcoding/startup/tasks.py:22-30`）
      → `set_http_policy(...)`（`gateway_status/__init__.py:57-67`）→ `_ensure_factory_wrapped()`。
11. **`httpx.Headers` 覆写语义已实测**：`headers['token'] = v` 就地替换同名（大小写不敏感），
    `headers.get('authorization')` 可取到 SDK 写入的 Bearer 值。
12. **`token` 头里是"裸凭据"，不带 `Bearer ` 前缀（责任人 2026-12-14 确认）**：
    登录 token 由 `src/chrys/kernel/aixcoding/auth/__init__.py:93` 原样 `.strip()` 返回，
    `src/chrys/service/llm/wire_client.py:161-162` 原样写入该头；
    `src/chrys/service/aixcoding/llm_queue/queue_cancel.py:228` 亦以 `headers={"token": ...}` 发送该值，
    且同文件 `:344-348` 以 `sdk.api_key` 的**裸值**兜底当取消凭据（与上述确认一致）。
    故 D2 写入 `token` 的必须是 `Authorization` 去掉 `Bearer ` 前缀后的裸值（Anthropic
    的 `x-api-key` 头本身即裸值），与登录 token 同形；**写入时不得补 `Bearer ` 前缀**。

## 1. 目标与非目标

**目标**（2026-12-16 责任人调整）：模型的请求头 `token` 取值规则——**有自定义 `api_key` 优先取
`api_key` 对应的值，否则取登录 token**：

1. 内网网关请求带自定义 `api_key`（`Authorization: Bearer` 头或 Anthropic 的 `x-api-key`
   头在场）时，`token` 头值 = `api_key` 裸值，压过登录 token；无论当前是否已登录。
2. 没有自定义 `api_key`（服务端下发 profile）时，`token` 头维持上游写入的登录 token，
   行为零变化。
3. 不设未登录限制：移除原「未登录 + 有 `api_key` 拒绝发送」的 gate（原来没有该限制）。
4. 公网 provider（非内网网关）行为零变化。

**非目标**：网关协议、catalog 下发契约、登录/委托流程、profile 表单 UI、上游源码均不动。

**路线**：A（HTTP 拦截层）。责任人 2026-12-14 裁决；路线 B（改上游 `wire_client.py`）作废，
仅在本文件 §9 留档备查。

## 2. 决策

### D1 凭据注入点：HTTP 拦截层（路线 A）

| 选项 | 做法 | 上游改动 | 评价 |
|---|---|---|---|
| **A（采纳）** | 在既有 `request` 钩子里，对"内网网关 + 有凭据头（`Authorization: Bearer` 或 `x-api-key`）"的请求，把 `token` 头值设为 `api_key` | **0 文件** | 位于 `stamp()` 之后，天然压过登录值；复用已安装钩子；所有入口自动覆盖 |
| B（作废） | `clients.py` 传 `api_key` 给 `RequestHeaders`，`stamp()` 内合并 | 2 文件 `+14/−2` | 语义在请求构建层更"正"，但要 R2 审批、登记、marker、auth 批次 design 重签 |

采纳 A 的理由：改动全在 `src/chrys/service/aixcoding/` 定制路径（零 R2），
且该钩子**已经在改请求头**（CSAS 头），不是新造机制。

### D2 值语义：`token` 头**替换为** `api_key`，不删除

| 选项 | 做法 | 评价 |
|---|---|---|
| **替换（采纳）** | `headers['token'] = <裸 key>`，即 `Authorization` 去掉 `Bearer ` 前缀后的值（Anthropic 为 `x-api-key` 裸值；术语见 §0.12：`token` 头不带前缀，与登录 token 同形） | 无论网关优先 `token` 还是 Bearer，拿到的都是 `api_key`；不依赖"无 `token` 时网关回退 Bearer"这一未验证行为 |
| 删除 | `del headers['token']` | 只在"网关确认会回退 Bearer"时安全；且丢失 `token` 头可能影响网关侧路由/归因 |

来源日志：detail 记 `token来源=api-key|login`，**不记录值**（对齐
`src/chrys/service/aixcoding/llm_queue/queue_cancel.py:337-342` 的 `token来源=请求头|api_key` 手法）。

### D3 网关认证方式（已确认）

网关用 `Bearer` 认证；`token` 头在场时优先。客户端因此**必须让 `api_key` 进 `token` 头**，
不能只靠 Bearer。D2 的"替换"正是此结论的直接实现。

### D4 未登录不设限制（2026-12-16 责任人调整，反转 2026-12-14 初版「语义缺口」立场）

反转依据：2026-12-14 初版曾把「未登录 + 有 `api_key` 也能发起请求」列为需纠正的语义缺口并
设计了客户端 gate；2026-12-16 责任人裁决改为**不设该限制**（该限制原来没有，不新增），只保留
token 头取值优先级规则。故本决策取代初版 D4 的 gate。

规则只有一条：**内网网关下，有自定义 `api_key` 就把 `token` 设为其裸值，否则沿用登录 token**。
未登录时照常发送（OpenAI 兼容为 `Authorization: Bearer <api_key>`，Anthropic 为
`x-api-key: <api_key>`，并同样把 `token` 设为该值），
不抛「请先登录」——该限制原来没有，不加。网关是已有逻辑、多前端共用，不改。

判据（全部在 hook 内可判定，零 profile 回读）：

```
内网网关 && 有 authorization(Bearer) 或 x-api-key  → 替换 token = api_key（裸值）   （无论是否已登录）
其余                                              → 原样不动                      （服务端 profile 登录 token / 公网 BYOK）
```

取 key 顺序：`Authorization: Bearer` 优先（去掉前缀取裸值）；没有 `Authorization` 时读
`x-api-key`（值本身即裸 key）。`Authorization` 存在但非 Bearer（如 `Basic`）视为非 profile
key，不回退 `x-api-key`。

不用 `get_login_session()`：只看请求头即可判定，少一次跨包调用、少一处失败面。

### D5 内网网关判定

`is_internal_gateway(url)`：取 `url.host`，与下列任一 host 相等即判内网（大小写不敏感）：

1. 当前 tier 的 auth/data 主机：`resolve_endpoints()[0/1]`
   （`kernel/aixcoding/auth/environments.py:79-110`，已含 `AIXCODING_AUTH_SERVER_URL` 覆盖）；
2. catalog 主机：`catalog_base_url()`（`service/aixcoding/models/catalog.py:269-274`，
   已含 `[model_catalog].base_url` 配置覆盖）；
3. update 主机：`resolve_check_base()`（`service/aixcoding/update/client.py:174`）；
4. 回环：`localhost` / `127.0.0.1` / `::1`。回环名单是**精确匹配**（取自 `urlsplit().hostname`），
   不含 `127.0.0.0/8` 其他地址（如 `127.0.0.2`）、`0.0.0.0` 或尾随点形式（如 `localhost.`）；
   这些地址按"非内网"处理（fail-open，不误拦，与改动前表现一致），如需支持请通过
   `AIXCODING_AUTH_SERVER_URL` / `[model_catalog].base_url` 显式指向该 host。

**局限（须责任人知晓）**：若用户的网关 host 不在上述任一来源里（既非 tier 默认、也未在
配置里覆盖），会被判为"外部"，凭据策略不生效——此时表现与改动前一致（`api_key` 不生效），
不会误拦。改用 `AIXCODING_AUTH_SERVER_URL` 或 `[model_catalog].base_url` 指向该 host
即可纳入。不新建统一 tier 注册表（ADR-0022 决策 7）。

## 3. 方案（路线 A 落地形态）

### 3.1 新增定制模块 `credential_policy.py`（零 R2）

`src/chrys/service/aixcoding/llm_call_interception/credential_policy.py`，约 130 行：

```python
def is_internal_gateway(url: str | httpx.URL) -> bool:
    """该 URL 的 host 是否属于内网部署（tier / catalog / update / 回环）。"""


def apply_credential_policy(request: httpx.Request, *, provider: str) -> None:
    """内网网关的凭据优先级：有自定义 ``api_key`` 用其裸值，否则沿用登录 token。"""
```

`apply_credential_policy` 内部：

1. `if not is_internal_gateway(request.url): return`
2. `api_key = _bearer_key(request)`（从 `Authorization: Bearer` 取裸值，scheme 大小写不敏感；
   无 `Authorization` 时回退读 `x-api-key` 裸值（Anthropic 路径）；空则 `return`，即无自定义 key
   时保留登录 token）
3. `request.headers["token"] = api_key` + detail 日志

所有判定自身失败必须**降级为放行**（记 detail），与既有钩子"元数据失败绝不打断模型调用"
的约定一致；本模块**不抛阻断错误**。

### 3.2 钩子接入 `hooks.py`（零 R2）

`build_http_hooks` 的 `request_hook` 增加一步，放在 `stamp_client_headers` 之前：

```python
async def request_hook(request: httpx.Request) -> None:
    await _handle_request(request, provider=provider, model=model)
    from .credential_policy import apply_credential_policy

    apply_credential_policy(request, provider=provider)
    stamp_client_headers(request)
```

`apply_credential_policy` 自身不抛阻断错误，因此置于 `_handle_request` 之外或之内皆可，
保留在 `_handle_request` 之后、`stamp_client_headers` 之前即可。

### 3.3 无拒绝形态（`interceptor.py` 不改）

2026-12-16 调整后本批不再给 `interceptor.py` 增加任何拒绝函数；`_sdk_block_type` 等既有
错误机制保持原样。i18n 目录不纳入本批。

## 4. 上游改动清单（R2）

**无。** 本批零上游文件改动（`clients.py` / `wire_client.py` / `loader.py` 均不碰）。

> 逐行归属（细则二）：判定与改写逻辑全部在 `src/chrys/service/aixcoding/llm_call_interception/`
> 定制路径；上游仅作为运行时被 patch 的既有对象（该 patch 属已登记批次 `llm-call-interception`，
> 本批不新增挂点）。

## 5. 定制点登记预告

**本批无 `gen_customizations.py` 登记项。** 改动均落在定制包
`src/chrys/service/aixcoding/llm_call_interception/` 内，而该工具的
`scan_markers()` 只扫上游文件（`iter_upstream_files` 过滤 `is_custom()`），
定制包内部 marker 不参与点级登记。两行 `# AIxCoding` 注释仅作 R3 升级冲突定位，
不是登记锚点——`gen_customizations.py --strict` 因此对本公司零登记预期、全绿。

| 文件 | R3 marker 锚（升级定位用，非登记） | 说明 |
|---|---|---|
| `src/chrys/service/aixcoding/llm_call_interception/credential_policy.py` | `AIxCoding credential-policy` | 凭据优先级本体 |
| `src/chrys/service/aixcoding/llm_call_interception/hooks.py` | `AIxCoding request-hook-credential` | `request_hook` 内一行调用 |

## 6. 测试策略

1. `aixcoding/tests/`（定制侧）：
   - `is_internal_gateway`：tier/catalog/update 主机、回环、公网 host、非法 URL。
   - `apply_credential_policy`（用 `httpx.Request` 构造）：
     - 内网 + 有 auth + 有 token → `token == api_key`，`authorization` 不变；
     - 内网 + 有 auth + 无 token（未登录）→ `token == api_key`，不抛错、不阻断；
     - 内网 + 无 auth + 有 token → 原样（登录 token）；
     - 公网 + 有 auth + 无 token → 原样（BYOK 不改写）；
     - 无 auth 无 token → 原样。
   - 降级：`is_internal_gateway` 内部抛错时不阻断（放行）。
2. `hooks.py` 集成：用 `httpx.MockTransport` 走真实 `build_http_hooks`，断言送达
   MockTransport 的请求头（覆盖"钩子顺序在 raw 日志之前"）。
3. 端到端（可选，需真实网关）：自定义 `api_key` 请求返回 200 且网关侧看到
   `token == api_key`（登录与未登录皆发送）。

## 7. 验证

```sh
uv run python aixcoding/tools/verify.py --smart --paths \
  src/chrys/service/aixcoding/llm_call_interception/credential_policy.py \
  src/chrys/service/aixcoding/llm_call_interception/hooks.py \
  aixcoding/tests/llm_call_interception/test_credential_policy.py
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_aixcoding_cli HEAD)"   # 期望：无上游 diff
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
uv run ruff check src/ tests/ scripts/chrys_test.py ...
uv run ruff format --check ...
uv run ty check --error-on-warning --python-platform linux src/chrys   # darwin/win32 同
```

## 8. 风险与回滚

| 风险 | 处置 |
|---|---|
| 删/换 `token` 头丢失网关侧用户归因与配额口径 | D2 选择"替换"而非删除，`token` 头始终在场；但值变为 `api_key`，归因口径变化须责任人接受 |
| 内网判定漏判自定义网关 host → 策略静默不生效 | D5 已列四个来源 + 回环；文档写明"不生效时与改动前一致"，可配 `AIXCODING_AUTH_SERVER_URL` 纳入 |
| 拦截层未安装（policy 注册失败）→ 策略静默不生效 | 与既有 CSAS 头同依赖，非新增失败面；启动任务失败已有 WARNING（`startup/__init__.py:39-59`） |
| 未登录 + 自定义 key 不再拒绝（按责任人要求） | 与改动前「未登录凭 `Authorization` 可请求」一致，不新增限制；仍写 `token == api_key` 使网关优先采信该 key |
| 钩子异常打断模型调用 | 所有判定降级为放行 + detail 日志，本模块不抛错 |
| 上游未来把 CSAS 头 hook 重构掉 | marker `# AIxCoding ...` 已在 `hooks.py`/`installer.py`；升级按 R3 冲突定位 |

回滚：删除 `credential_policy.py`、还 `hooks.py` 一行调用、移除测试与文档更新；
无数据迁移、无兼容期、无上游 diff。

## 9. 备选留档（路线 B，未采纳）

`clients.py::_build_client_stack` 传 `api_key=`、`wire_client.py::RequestHeaders` 加字段并在
`stamp()` 内合并 `token来源 = 静态 token > api_key > 登录态`：2 上游文件 `+14/−2`，
需 R2 审批 + 定制点登记 + auth 批次 design（`auth/design.md` 现写"登录覆盖静态 token"）重签。
仅在"必须在内网判定成立之前就完成语义（如上游将来提供 profile 级钩子）"时重启。
