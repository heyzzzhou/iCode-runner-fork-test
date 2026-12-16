# 需求：自定义模型凭据的内网网关优先级（llm-credential-precedence）

> 活文档（R10，不签认）；需求事实以本文为准，方案与决策见同目录 `design.md`。
> 2026-12-14 初版：责任人诉求落盘，交由实施 AI 接手。

## 背景

iCode 作为内网 TUI 通过自有 LLM 网关访问模型。**网关用 `Bearer` 认证**，同时识别
`token` 与 `Authorization` 两个请求头，并存时**优先采信 `token` 头**（责任人 2026-12-14 确认）。
`token` 头由登录态在发送时注入（`src/chrys/service/llm/wire_client.py:161-162`，
`chrys.kernel.aixcoding.auth.login_token_header_value()`）。

模型 profile 的 `api_key` 只进入 SDK 标准的 `Authorization: Bearer <key>`
（`src/chrys/service/llm/clients.py:482、530-538 → sdk_kwargs["api_key"]`；实测空白 key 时
SDK 完全不发 `Authorization` 头）。

两条凭据通道的实际效果：

| 通道 | 来源 | 落到哪个 header | 网关行为 |
|---|---|---|---|
| profile `api_key` | 显式值 → provider 环境变量 → 默认 | `Authorization: Bearer` | 可识别；**但 `token` 存在时被优先规则压过** |
| 登录 token | `get_login_session().stored_token`，发送时解析 | `token` | 优先采信 |

因此在内网场景下，**已登录时**用户在自定义 profile 里填 `api_key`，请求虽带
`Authorization: Bearer <key>`，网关仍用登录 `token` 认证——自定义 key 不生效。

另有一处行为（责任人 2026-12-16 调整确认）：**未登录时**，登录 token 头不发送，
请求只剩 `Authorization: Bearer <profile api_key>`，网关按 `Authorization` 认下来。
该行为原来没有限制。注：2026-12-14 初版曾把它列为「需要纠正的语义缺口」并要求未登录拒绝，
2026-12-16 责任人裁决**反转**为不设未登录限制（不新增原来没有的 gate）；统一规则为
「请求头 `token` 取值：有自定义 `api_key` 优先取 `api_key` 对应的值，否则取登录 token」。

本地 mock 看不出上述差异：`aixcoding/mock/model_catalog/server.py:411-427` 的
`/v1/chat/completions` 不校验任何凭据，直接 200。

模型 profile 的"服务端下发 / 用户自定义"共存机制已于 2026-11-17（提交 `18ac293f`）落地：
服务端下发文件带 `synced_from_server: true`，用户自定义文件不带标记、同步不触碰；
同 id 冲突时服务端覆盖自定义（`catalog.py:1041` WARNING）。共存使自定义 profile 能存活，
但没有解决凭据优先级的问题。

## 需求目标

1. **自定义 profile 填写的 `api_key` 要能生效**：模型请求头 `token` 的取值规则为
   ——**有自定义 `api_key` 优先取 `api_key` 对应的值，否则取登录 token**。
   已登录与未登录均按此取值，网关侧 `token` 头值等于该 `api_key`。
   （责任人原话：自定义和服务端共存时，自定义的 `api_key` 需要有高优先级，否则后端
   永远优先识别请求头 token，模型自定义就无从谈起。）
2. **未登录不设限制**：移除未登录发送限制（原来没有该限制，不新增 gate）。
   未登录且有自定义 `api_key` 时照常发送。
3. 服务端下发 profile（不带 `api_key`）继续走登录 token，行为零变化。
4. 公网 provider（非内网网关）行为零变化：不改写凭据头。
5. `Authorization: Bearer` 既有行为不变（有 key 则发）。
6. 凭据来源可观测（日志注明本次 token 来自"api-key"，不记录 token 值）。

## 用户场景

- 用户拿模型配置文件 `~/.chrys/models/<id>.yaml`，在服务端下发模型之外自建一个 profile，
  填入自己的网关凭据（例如传给第三方/子账号/测试网关的 token），期望直接生效，
  而不是被迫手工 `export` 环境变量或改动登录账号。
- 用户同时保有官方登录态，需要"自定义 profile 用自己的凭据，官方 profile 用登录态"，
  两者在同一进程内并存。

## 非目标

- 不改网关侧鉴权协议或网关的拒绝行为（网关是多前端共用既有逻辑，责任人已明确不动）。
- 不改服务端模型目录下发契约（`catalog.py` 的"不下发 api_key"语义保持）。
- 不改登录/登出流程、委托凭据（`delegation.py`）语义。
- 不在本次做 profile UI 表单改版（只做凭据发送链路的 token 头取值）。
- 不改任何上游源码（路线 A：全部落在 `src/chrys/service/aixcoding/` 定制路径）。

## 验收标准

- [x] 已登录 + 内网网关 + 自定义 profile 填了 `api_key` 时，发往后端的请求
      `token` 头值等于该 `api_key`；`Authorization: Bearer <api_key>` 同时存在。
- [x] 未登录 + 内网网关 + profile 填了 `api_key` 时，照常发起模型请求（不限制），
      `token` 头值等于该 `api_key`，`Authorization: Bearer <api_key>` 同时存在。
- [x] 服务端下发 profile（无 `api_key`）+ 内网网关时，`token` 头仍等于登录 token（零变化）。
- [x] 公网 provider（非内网网关）任何登录态下：`token` / `Authorization` 头均不被改写。
- [x] 未登录 + 无 `api_key` 时，行为与改动前一致（原有失败路径不变）。
- [x] 含 `{{ENV_VAR}}` / `{{!command}}` 占位符的 `api_key` 同样生效（`clients.py` 已解析，hook 只管头）。
- [x] 日志可区分凭据来源，且不输出凭据值。
      注：仅替换（`api-key` 来源）时落 detail 日志；`login` 来源无正向日志。按责任人 2026-12-15
      裁决记为已接受偏差（见 `self-review.md`）。
- [x] `uv run python aixcoding/tools/verify.py --smart --paths <改动文件>` 与 `check_docs --closure` 全绿；
      `check_r2_diff.py` 无上游 diff。
      注：`verify.py` 因沙箱 basetemp/xdist 缺陷未能产出，改用等价的两条 pytest 命令
      （目标用例 + 完整定制套件）作为证据，见 `verification.md`。

> 2026-12-15 核对：以上验收项均已有实现 + 测试/记录证据（`aixcoding/tests/llm_call_interception/test_credential_policy.py`，
> 35 passed；`verification.md`、`self-review.md`）。
> 2026-12-16 责任人调整：token 头取值规则改为「有自定义 api_key 优先取 api_key，否则取登录 token」，
> 去掉未登录发送限制；设计/代码/测试同步更新，验证见 `verification.md` 2026-12-16 节。

## 开放问题

1. **内网网关判定口径**：按 `design.md` D5 的四个 host 来源（tier / catalog / update / 回环）。
   若你的自定义网关 host 不在这些来源里，策略不生效（等价改动前），需通过
   `AIXCODING_AUTH_SERVER_URL` 或 `[model_catalog].base_url` 纳入——需责任人确认该口径可接受。
2. **归因口径**：`token` 头值被替换为 `api_key` 后，网关侧按 `api_key` 归属而非登录用户，
   配额/统计口径会变——需责任人确认可接受（设计 D2 已选"替换"而非"删除"，头始终在场）。
