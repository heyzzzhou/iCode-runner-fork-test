# 任务清单：自定义模型凭据的内网网关优先级（llm-credential-precedence）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文
> （DEVELOPMENT.md §4 第 1 步），再读同目录 `design.md` 与 `requirements.md`。

## 状态

**2026-12-16 责任人调整**：token 头取值规则改为「有自定义 `api_key` 优先取 `api_key` 对应值，
否则取登录 token」；去掉未登录发送限制（原来没有的限制不加）。代码/测试/文档已同步，
`interceptor.py` 不再新增函数（回退 `raise_credential_block`）。独立评审唯一保留的 blocker
（mock 明文日志）已回退处置（mock 相对 HEAD 零 diff）；design 重签项经复审撤回（按 R10 分档
R2 清单未变无需重签，头部确认日期由责任人更新为 2026-12-16）。
**PR #185 Peer Review 后修复**：补齐 Anthropic `x-api-key` 凭据通道（blocker-1）、补 T8/H4/H5
测试、文档引用路径与 D5 回环边界说明、`_log_degrade` 保留理由注释。详见 `verification.md` 2026-12-16 PR 评审修复节。

**2026-12-14 实施完成（路线 A，零上游改动）**：design 已签认；源码、测试、文档六件均已落盘，
分支 `fix/llm-credential-precedence`。目标测试 33 passed、完整定制套件 1770 passed
（6 项环境失败与改动无关）、Ruff/Format/Ty 三平台/R2 diff/定制点对账全绿。
剩余仅 `self-review.md` 头部签认（R10，责任人本人）——签后 `check_docs --closure` 转绿。
详见 `verification.md` / `self-review.md`。

## 给接手 AI 的上下文（已查证，勿重复考古）

- **网关用 `Bearer` 认证**，同时识别 `token`/`Authorization`，并存时优先 `token`
  （责任人 2026-12-14）。所以 `api_key`（只进 Authorization）在已登录时被压过——本批要翻转的核心。
- `api_key` 只进 `Authorization: Bearer`：`clients.py:482,530-538,565`。
- **空白 key 时 SDK 完全不发 `authorization`**（实测 `authorization = None`；
  `clients.py:396-398` 用 `_empty_openai_api_key_provider`）。⇒ **有该头 ⇔ profile 填了 key**。
- **未登录时 `token` 头不发**（`login_token_header_value()` 返 `""`）。⇒ **有该头 ⇔ 已登录**。
- 全仓唯一写 `token` 头：`wire_client.py:161-162`；它**晚于** `chat_options.extra_headers`
  合并（:144-149），静态 `token` 会被登录值覆盖——所以必须在其后（HTTP 层）翻转。
- **`token` 头是裸凭据，不带 `Bearer ` 前缀**（责任人 2026-12-14 确认，design §0.12）：
  改写时必须把 `Authorization` 的 `Bearer ` 剥掉再写入，不得补前缀；
  `queue_cancel.py:344-348` 以 `sdk.api_key` 裸值当 `token` 头凭据即同形先例。
- **已有零 R2 拦截层**：`service/aixcoding/llm_call_interception/`
  - `installer.py:21-83` monkey-patch `_build_profile_http_client`，不改上游；
  - `hooks.py:25-33` 的 httpx request hook 已在改头（`client_headers.py:60-67`）；
  - 启动必装：`app/cli/app.py:186` → `aixcoding_startup()` → `tasks.py:22-30`
    → `gateway_status/__init__.py:57-67` → `_ensure_factory_wrapped()`；
  - `installer.py:33-46` 保证该 hook 排在 `raw_http_log` 之前。
- `httpx.Headers['token'] = v` 就地替换同名（大小写不敏感），已实测。
- `api_key` 必须是字符串，`api_key: 12123` 会 `ModelProfileLoadError`（`loader.py:224-226`）。
- 引擎先于登录完成构建（`auth/__init__.py:74-76`），**构建期 gate 不可用**。
- 本地 mock `/v1/chat/completions` 不校验凭据（`server.py:411-427`），本地看不出效果。

## 待办

- [x] 责任人签认 `design.md`（编辑头部：状态→已确认、填确认日期）。
- [x] 确认 design D5 内网判定口径（tier / catalog / update / 回环四源）与 D2 归因口径变化。
- [x] 签认后实施（**两处定制文件，零上游**）：
      - 新增 `llm_call_interception/credential_policy.py`：`is_internal_gateway()` +
        `apply_credential_policy()`；
      - `hooks.py::request_hook` 加一行调用（放在 `stamp_client_headers` 之前）。
      - 注：2026-12-16 调整后 `interceptor.py` 不新增函数，原 `raise_credential_block` 已移除。
- [x] 定制点核对：定制包内 marker 不进 `gen_customizations` 登记（工具只扫上游文件）；design §5 已据此改为「无需登记」。
- [x] 测试：`aixcoding/tests/llm_call_interception/test_credential_policy.py` 覆盖判定矩阵、降级、日志不记值、hook 集成、行为锚定（33 passed）。
- [x] 验证：`check_r2_diff.py`（零 diff）、`gen_customizations.py --strict`、ruff/format、ty 三平台通过；`verify.py --smart` 因沙箱环境缺陷未作为证据，已用等价拆解命令覆盖两个子序列。
- [x] 双 AI 自审（原评审无 blocker + 2026-12-16 调整独立评审：mock 明文 blocker 已回退处置、design 重签项经复审撤回）→ `self-review.md` 已签认。PR 待提。

## 挂起/已否决

- **路线 B（改上游 `wire_client.py` + `clients.py`）**：责任人 2026-12-14 改为路线 A 后作废；
  仅留档于 design §9（2 上游文件 +14/−2、需 R2 审批与 auth design 重签）。
- **D4c（网关拒绝无 `token` 的内网流量）**：否决——网关是多前端共用既有逻辑，不能改。
- **构建期 gate**：否决——引擎先于登录构建，会拦死登录流程。
- **新增独立 profile 字段（如 `gateway_token`）**：否决——需动 `loader`/`schema`/TUI 表单，
  且用户诉求是"填 `api_key` 就生效"。

## 验证命令备忘

```sh
uv run python aixcoding/tools/verify.py --smart --paths <改动文件>
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_iCode HEAD)"
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```
