# 设计：自定义模型凭据的内网网关优先级（llm-credential-precedence）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-14
- 确认意见：

> 2026-12-14 初版（AI 起草，待责任人签认）；同日按责任人裁决改为**路线 A（HTTP 拦截层，
> 零上游改动）**。本文档是需求 `requirements.md` 的方案落点；
> **方案签认前不得改任何源码**（DEVELOPMENT.md §4 铁律）。

## 0. 前置事实（2026-12-14 实证 + 责任人确认）

1. **内网网关用 `Bearer` 认证**（责任人 2026-12-14 确认）。网关同时识别 `token` 与
   `Authorization` 两个头，并存时优先 `token`。因此 `token` 头在场时的值是实际凭据。
2. **`api_key` 只进 `Authorization: Bearer`**：`clients.py:482` 解析 →
   `:530-538` 传入 `_build_client_stack` → `:565` `sdk_kwargs["api_key"]` → SDK 生成 Bearer。
   实测报文：`authorization: Bearer 12123`，`token: 未发送`。
3. **空白 key 时 SDK 不发 `Authorization`**（实测：`authorization = None`，
   `'authorization' in headers == False`；keyless 批次 `clients.py:396-398` 用
   `_empty_openai_api_key_provider` 返回 `""`）。所以**"请求带 `authorization`" ⇔ "该 profile 填了 key"**，
   hook 层无需回读 profile。
4. **未登录时 `token` 头不发送**：`login_token_header_value()` 返回 `""`
   （`auth/__init__.py:69-83`）。所以**"请求带 `token`" ⇔ "当前有登录态"**。
5. **全仓唯一写 `token` 头的位置**：`wire_client.py:161-162`
   （`if login_token: headers["token"] = login_token`），取值函数
   `chrys/kernel/aixcoding/auth/__init__.py:69`（定制路径）。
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
    登录 token 由 `auth/__init__.py:93` 原样 `.strip()` 返回，`wire_client.py:161-162`
    原样写入该头；`queue_cancel.py:228` 亦以 `headers={"token": ...}` 发送该值，
    且同文件 `:344-348` 以 `sdk.api_key` 的**裸值**兜底当取消凭据（与上述确认一致）。
    故 D2 写入 `token` 的必须是 `Authorization` 去掉 `Bearer ` 前缀后的裸值，
    与登录 token 同形；**写入时不得补 `Bearer ` 前缀**。

## 1. 目标与非目标

**目标**：

1. 已登录时，自定义 profile 的 `api_key` 成为发往内网网关的实际凭据
   （`token` 头值 = `api_key`），压过登录 token。
2. 未登录时，即使 profile 配了 `api_key` 也不得放行模型请求，返回可行动的登录指引。
3. 服务端下发 profile（无 `api_key`）、公网 provider（非内网网关）行为零变化。

**非目标**：网关协议、catalog 下发契约、登录/委托流程、profile 表单 UI、上游源码均不动。

**路线**：A（HTTP 拦截层）。责任人 2026-12-14 裁决；路线 B（改上游 `wire_client.py`）作废，
仅在本文件 §9 留档备查。

## 2. 决策

### D1 凭据注入点：HTTP 拦截层（路线 A）

| 选项 | 做法 | 上游改动 | 评价 |
|---|---|---|---|
| **A（采纳）** | 在既有 `request` 钩子里，对"内网网关 + 有 `authorization`"的请求，把 `token` 头值设为 `api_key` | **0 文件** | 位于 `stamp()` 之后，天然压过登录值；复用已安装钩子；所有入口自动覆盖 |
| B（作废） | `clients.py` 传 `api_key` 给 `RequestHeaders`，`stamp()` 内合并 | 2 文件 `+14/−2` | 语义在请求构建层更"正"，但要 R2 审批、登记、marker、auth 批次 design 重签 |

采纳 A 的理由：改动全在 `src/chrys/service/aixcoding/` 定制路径（零 R2），
且该钩子**已经在改请求头**（CSAS 头），不是新造机制。

### D2 值语义：`token` 头**替换为** `api_key`，不删除

| 选项 | 做法 | 评价 |
|---|---|---|
| **替换（采纳）** | `headers['token'] = <裸 key>`，即 `Authorization` 去掉 `Bearer ` 前缀后的值（术语见 §0.12：`token` 头不带前缀，与登录 token 同形） | 无论网关优先 `token` 还是 Bearer，拿到的都是 `api_key`；不依赖"无 `token` 时网关回退 Bearer"这一未验证行为 |
| 删除 | `del headers['token']` | 只在"网关确认会回退 Bearer"时安全；且丢失 `token` 头可能影响网关侧路由/归因 |

来源日志：detail 记 `token来源=api-key|login`，**不记录值**（对齐
`queue_cancel.py:337-342` 的 `token来源=请求头|api_key` 手法）。

### D3 网关认证方式（已确认）

网关用 `Bearer` 认证；`token` 头在场时优先。客户端因此**必须让 `api_key` 进 `token` 头**，
不能只靠 Bearer。D2 的"替换"正是此结论的直接实现。

### D4 未登录 gate：客户端（不选 D4c）

责任人 2026-12-14：网关是已有逻辑、多前端共用，**不能改**。故 D4c（网关拒绝无 `token`
的内网流量）出局，gate 必须在客户端。

判据（全部在 hook 内可判定，零 profile 回读）：

```
内网网关 && 有 authorization && 有 token  → 替换 token = api_key   （D1/D2，已登录自定义）
内网网关 && 有 authorization && 无 token  → 抛「请先登录」         （D4 gate，未登录自定义）
其余                                      → 原样不动               （服务端 profile / 公网 BYOK）
```

- 构建期 gate **否决**：引擎在登录完成前构建（`auth/__init__.py:74-76`），会拦死登录流程。
- 不用 `get_login_session()`：`token` 头存在与否已是登录态的直接投影（前置事实 4），
  少一次跨包调用、少一处失败面。

### D5 内网网关判定

`is_internal_gateway(url)`：取 `url.host`，与下列任一 host 相等即判内网（大小写不敏感）：

1. 当前 tier 的 auth/data 主机：`resolve_endpoints()[0/1]`
   （`kernel/aixcoding/auth/environments.py:79-110`，已含 `AIXCODING_AUTH_SERVER_URL` 覆盖）；
2. catalog 主机：`catalog_base_url()`（`service/aixcoding/models/catalog.py:269-274`，
   已含 `[model_catalog].base_url` 配置覆盖）；
3. update 主机：`resolve_check_base()`（`service/aixcoding/update/client.py:174`）；
4. 回环：`localhost` / `127.0.0.1` / `::1`。

**局限（须责任人知晓）**：若用户的网关 host 不在上述任一来源里（既非 tier 默认、也未在
配置里覆盖），会被判为"外部"，凭据策略不生效——此时表现与改动前一致（`api_key` 不生效），
不会误拦。改用 `AIXCODING_AUTH_SERVER_URL` 或 `[model_catalog].base_url` 指向该 host
即可纳入。不新建统一 tier 注册表（ADR-0022 决策 7）。

## 3. 方案（路线 A 落地形态）

### 3.1 新增定制模块 `credential_policy.py`（零 R2）

`src/chrys/service/aixcoding/llm_call_interception/credential_policy.py`，约 80 行：

```python
def is_internal_gateway(url: str | httpx.URL) -> bool:
    """该 URL 的 host 是否属于内网部署（tier / catalog / update / 回环）。"""


def apply_credential_policy(request: httpx.Request, *, provider: str) -> None:
    """内网网关的凭据优先级：已登录用 profile 的 ``api_key``，未登录拒绝。"""
```

`apply_credential_policy` 内部：

1. `if not is_internal_gateway(request.url): return`
2. `bearer = request.headers.get("authorization", "").removeprefix("Bearer ").strip()`
   （大小写不敏感地取 scheme；空则 `return`）
3. `if request.headers.get("token"): request.headers["token"] = bearer` + detail 日志
4. `else: raise_credential_block(provider)`（未登录）

所有判定自身失败必须**降级为放行**（记 detail），与既有钩子"元数据失败绝不打断模型调用"
的约定一致；**只有第 4 步的拒绝是有意阻断**。

### 3.2 钩子接入 `hooks.py`（零 R2）

`build_http_hooks` 的 `request_hook` 增加一步，放在 `stamp_client_headers` 之前：

```python
async def request_hook(request: httpx.Request) -> None:
    await _handle_request(request, provider=provider, model=model)
    from .credential_policy import apply_credential_policy

    apply_credential_policy(request, provider=provider)  # 抛错即阻断（有意为之）
    stamp_client_headers(request)
```

`apply_credential_policy` 的拒绝走抛异常，不经 `_handle_request` 的 try/except
（那里会吞掉 handler 异常并放行），因此必须在它之外调用。

### 3.3 拒绝形态 `interceptor.py`（零 R2）

新增 `raise_credential_block(provider: str) -> NoReturn`：复用既有 `_sdk_block_type(provider)`
（`interceptor.py:176-196`）抛 provider SDK 家族错误，**避免被 SDK 当网络错误重试**
（OpenAI/Anthropic 只重试连接错误与 408/409/429/5xx）。detail 记 `reason=unauthenticated_byok`。

文案「未登录状态下不能使用自定义 API Key 请求内网模型，请先登录。」**用纯字符串常量**
（责任人 2026-12-14 裁决）：i18n 的 `msg()` extract 扫描整个 `src/chrys`，新增一条定义须同步刷新
POT/PO/MO + `_catalog_oracle_ids.py` 四处生成产物，超出本批三文件范围；且同文件既有
`raise_http_block` 的用户可见文案即纯字符串 `_PUBLIC_BLOCK_MESSAGE`，拦截层（定制包）零
`msg()` 先例。i18n 目录不纳入本批。

## 4. 上游改动清单（R2）

**无。** 本批零上游文件改动（`clients.py` / `wire_client.py` / `loader.py` 均不碰）。

> 逐行归属（细则二）：判定与改写逻辑全部在 `src/chrys/service/aixcoding/llm_call_interception/`
> 定制路径；上游仅作为运行时被 patch 的既有对象（该 patch 属已登记批次 `llm-call-interception`，
> 本批不新增挂点）。

## 5. 定制点登记预告

**本批无 `gen_customizations.py` 登记项。** 三处改动均落在定制包
`src/chrys/service/aixcoding/llm_call_interception/` 内，而该工具的
`scan_markers()` 只扫上游文件（`iter_upstream_files` 过滤 `is_custom()`），
定制包内部 marker 不参与点级登记。三行 `# AIxCoding` 注释仅作 R3 升级冲突定位，
不是登记锚点——`gen_customizations.py --strict` 因此对本公司零登记预期、全绿。

| 文件 | R3 marker 锚（升级定位用，非登记） | 说明 |
|---|---|---|
| `src/chrys/service/aixcoding/llm_call_interception/credential_policy.py` | `AIxCoding credential-policy` | 凭据优先级与未登录 gate 本体 |
| `src/chrys/service/aixcoding/llm_call_interception/hooks.py` | `AIxCoding request-hook-credential` | `request_hook` 内一行调用 |
| `src/chrys/service/aixcoding/llm_call_interception/interceptor.py` | `AIxCoding credential-block` | `raise_credential_block` |

## 6. 测试策略

1. `aixcoding/tests/`（定制侧）：
   - `is_internal_gateway`：tier/catalog/update 主机、回环、公网 host、非法 URL。
   - `apply_credential_policy`（用 `httpx.Request` 构造）：
     - 内网 + 有 auth + 有 token → `token == api_key`，`authorization` 不变；
     - 内网 + 有 auth + 无 token → 抛凭据错误；
     - 内网 + 无 auth + 有 token → 原样；
     - 公网 + 有 auth + 无 token → 原样（BYOK 不拦）；
     - 无 auth 无 token → 原样。
   - 降级：`is_internal_gateway` 内部抛错时不阻断（放行）。
2. `hooks.py` 集成：用 `httpx.MockTransport` 走真实 `build_http_hooks`，断言送达
   MockTransport 的请求头（覆盖"钩子顺序在 raw 日志之前"）。
3. 端到端（可选，需真实网关）：已登录 + 自定义 `api_key` 请求返回 200 且网关侧看到
   `token == api_key`；未登录 + `api_key` 在客户端即被拒。

## 7. 验证

```sh
uv run python aixcoding/tools/verify.py --smart --paths \
  src/chrys/service/aixcoding/llm_call_interception/credential_policy.py \
  src/chrys/service/aixcoding/llm_call_interception/hooks.py \
  src/chrys/service/aixcoding/llm_call_interception/interceptor.py \
  aixcoding/tests/<新增测试>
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
| 在 request hook 抛错被 SDK 重试放大 | 用 provider SDK 家族错误（非连接类/非 4xx-5xx），SDK 不重试 |
| 钩子异常打断模型调用 | 所有判定降级为放行 + detail 日志；只有"未登录 + 有 key + 内网"这一确定条件才抛 |
| 上游未来把 CSAS 头 hook 重构掉 | marker `# AIxCoding ...` 已在 `hooks.py`/`installer.py`；升级按 R3 冲突定位 |

回滚：删除 `credential_policy.py`、还 `hooks.py` 一行调用与 `interceptor.py` 的
`raise_credential_block`、移除测试与登记行；无数据迁移、无兼容期、无上游 diff。

## 9. 备选留档（路线 B，未采纳）

`clients.py::_build_client_stack` 传 `api_key=`、`wire_client.py::RequestHeaders` 加字段并在
`stamp()` 内合并 `token来源 = 静态 token > api_key > 登录态`：2 上游文件 `+14/−2`，
需 R2 审批 + 定制点登记 + auth 批次 design（`auth/design.md` 现写"登录覆盖静态 token"）重签。
仅在"必须在内网判定成立之前就完成语义（如上游将来提供 profile 级钩子）"时重启。
