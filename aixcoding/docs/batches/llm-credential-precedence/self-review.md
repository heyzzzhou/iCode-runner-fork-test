# 自评审记录：自定义模型凭据的内网网关优先级（llm-credential-precedence）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-15
- 确认意见：已确认
- 开发 AI：WorkBuddy Deepseek-V4.1-Flash
- 评审 AI：独立只读评审子代理（general-purpose，与主力开发会话隔离，2026-12-14）

> 头部签认留白说明：按 R10，状态「已确认」与确认日期只能由责任人本人填写。本文件正文的评审证据已完整，待责任人测试后签认即可让 `check_docs --closure` 转绿。

## 2026-12-14 评审结论：无技术 blocker

- 轮次：1 轮（独立只读评审：无 blocker + 4 minor → 采纳其中 2 项 minor 修复并复验）。
- 方案与实现评估：签认的路线 A（HTTP 拦截层、零上游改动）与实现一致——凭据优先级翻转、`未登录 BYOK` 阻断、fail-open 降级、SDK 家族错误避免重试四项目标均有代码与行为锚定；纯字符串拒绝文案符合责任人裁决（避免触发 i18n catalog 刷新）；design §3.3/§5 的两处措辞已按裁决与工具实际行为修正并留痕。
- 验证摘要：目标测试 **33 passed**；完整定制套件 **1770 passed / 6 failed（环境缺 `sha256sum`，与改动无关）/ 49 skipped**；Ruff/Format 通过；Ty 三平台通过；`check_r2_diff` OK；`gen_customizations --strict` OK。详见 `verification.md`。

### 采纳并修复的 minor

1. **三源全失败时无日志（可观测性缺口）**：`_internal_hosts()` 三个内网主机源全部失败时静默返回空集，而 design §3.1 要求判定失败记 detail。修复：每个失败源记一条 detail（配置正常时不触发，避免刷屏）；补行为锚定测试（恢复真实 `_internal_hosts`、monkeypatch 三个来源抛错、断言 detail 日志）。
2. **三个真实主机源零覆盖**：原测试用 monkeypatch 打桩 `_internal_hosts`，三个接入点（tier/catalog/update）未被真正调用验证。修复：新增不 mock 被测符号的行为锚定用例——恢复真实 `_internal_hosts`，分别 monkeypatch 三个来源函数返回特定 URL，断言三个 host 均被识别为内网。

### 未修 minor（责任人拍板不修）

1. **缓存主机集**（性能）：`_internal_hosts()` 每次判定重算三个源。属请求热路径，但三源均为本地内存/配置读取、成本极低；引入缓存需处理失效与并发，违反 R5 最小变更，**不修**。
2. **测试全局状态泄漏疑点**：评审指出 `test_hook_policy_handler_cannot_contain_the_refusal` 中的 `set_http_policy(NoopPolicy())` 未显式复位。经查 `conftest.py` 的 `clean_http_interception` autouse fixture 在每个测试前后均 `set_http_policy(None)`，不存在跨测试泄漏，**不改代码**。

### 关键设计陷阱的规避（评审 T3 核查）

- **拒绝异常被吞**：`apply_credential_policy` 的判定阶段在 `suppress(Exception)` 内（fail-open），但拒绝动作 `raise_credential_block` 在抑制块**之外**——初版曾把拒绝放进抑制块导致未登录 BYOK 被静默放行，已自查发现并修正；hook 侧调用置于 `_handle_request` 的 try/except 之外，行为锚定测试断言请求零次到达 transport。
- **空 host 降级方向**：初版把空/非法 URL 判为内网（误拦），已修正为「非内网→放行」。
- **token 裸值**：`Authorization: Bearer xxx` 剥离前缀后写入 `token` 头，不带 `Bearer`（design §0.12 / `src/chrys/service/aixcoding/llm_queue/queue_cancel.py:344-348` 同形先例）。
- **SDK 家族错误**：`raise_credential_block` 复用 `_sdk_block_type(provider)` 抛 openai/anthropic 家族错误，避免被 SDK 当网络错误重试。

### 独立评审执行的核查

评审子代理以只读方式 deep read 5 个改动文件、读 `DIRECTORY.md` §3 判断 service→kernel 依赖方向、跑目标测试，并按 T1 方向 / T2 权衡 / T3 实现深读 / T4 风险四框架产出结论：**无 blocker**。4 项 minor 见上（2 项已修、2 项说明不修）。

### 未修项

- 无技术 blocker。
- `check_docs --closure` 的最后一步（`self-review.md` 状态→已确认、填日期）按 R10 只能由责任人本人完成；AI 未代填。两件必需文件均已补齐，签认后 closure 转绿。

## 2026-12-15 复核独立评审意见（评审对象 `1208aae1`，基线 `fa1c14c6`）处理记录

责任人 2026-12-15 裁决：评审 4 项 minor 全部**记为文档/行为偏差留痕**，不改 `design.md` 正文（避免重签）、不改代码（R5 最小变更）。评审结论：通过、无 blocker。

1. **日志口径偏差（评审 minor 1）——记为偏差，不修**：`design.md` D2 写 `detail 记 token来源=api-key|login`，实际 `credential_policy.py:125-135` 仅在替换分支记 `api-key`；`login` 分支（内网 + 无 `authorization` 的服务端 profile）不落日志。理由：补 `login` 日志会给所有登录用户的内网请求新增每请求一条 detail 日志（现状仅自定义 key 替换时记），噪音大于收益；改 design 正文需责任人重新签认（R10）。本条追加即完成留痕，行为不变。
2. **空 `token` 头值被判"未登录"（评审 minor 2）——接受**：`bool(headers.get("token"))` 对空串为 False；上游 `wire_client.py:161-162` 仅在登录 token 非空时写该头，正常链路不可达，与「`token` 在场 ⇔ 登录态」前提自洽。
3. **行数偏差（评审 minor 3）——记为偏差，不修**：`design.md` §3.1 写「约 80 行」，实际 140 行（日志/降级辅助占多）；属估算偏差，不改 design 正文（避免重签）。
4. **`_internal_hosts()` 每请求重算（评审 minor 4）——同意自评审裁决不修**：三源均为本地内存/配置读取、成本极低；缓存需处理失效与并发，违反 R5 最小变更。

评审人本机复跑门禁与开发侧一致：目标测试 33 passed；`check_r2_diff` 零上游改动；`gen_customizations --strict` OK；Ruff check/format 通过；Ty 三平台通过；`check_docs --closure` 仅剩本文件状态签署一项。

## 2026-12-16 责任人调整记录（非新评审）

责任人调整需求：请求头 `token` 取值规则为「有自定义 `api_key` 优先取 `api_key` 对应的值，
否则取登录 token」；去掉未登录发送限制（原来没有该限制）。据此：
- `credential_policy.apply_credential_policy` 去掉登录态判断与拒绝分支，内网 + 有 Bearer key
  即写 `token = api_key`；`interceptor.raise_credential_block` 移除；`hooks.py` 调用不变。
- 测试更新为未登录自定义 key 照常发送且 `token == api_key`，目标测试 **34 passed**；
  ruff/format、`check_docs`/`--closure`、`check_r2_diff`、`gen_customizations --strict` 全绿。
- 文档（design/requirements/test-plan/plan/verification）同步；按 R10 分档（签认后仅 R2 清单变更须重签，本批 R2 清单未变、零上游）design 无需重签；头部确认日期由责任人于 2026-12-16 更新。

## 2026-12-16 调整后的独立评审处置（评审 AI：独立只读评审子代理，general-purpose）

评审对象：本分支未提交的 11 文件调整（相对 `1208aae1`）。结论：代码本身正确、零上游 diff，
初判 2 个治理/安全层 blocker + 1 个 minor；**复审撤回 design 重签 blocker，保留 1 个 blocker（mock 明文）+ 1 个 minor**：
1. **design 签认失效（R10）——复审撤回，非 blocker**：`DEVELOPMENT.md:106` 签认分档明确
   决策档签认后仅 R2 清单（上游改动批准对象）变更须重签，其他内容变更不重签；本批 R2 清单
   为「无」且零上游 diff，故 design 正文修改无需重签。头部确认日期仍由责任人更新为 2026-12-16。
   此前本评审段所写「必须重签」与 2026-12-16 节撤回「design 无需重签」的说法均以此为准纠正。
2. **mock 凭据日志改明文（安全回退 + 范围外）——保留 blocker，已处置**：`aixcoding/mock/model_catalog/server.py`
   删掉 `_mask_value` 并明文打印 `authorization`/`token`，无契约测试且与凭据批次无关。
   处置：**回退**该 mock 明文改动（恢复 `_mask_value` 打码与 README 描述），`aixcoding/mock/`
   相对 HEAD 零 diff，本批保持零范围外改动。
3. **minor**：补写「未登录不设限」对 2026-12-14「语义缺口」立场的反转依据（design §D4 与
   requirements 背景已补）。

（本地复跑证据见 `verification.md` 2026-12-16 节。）

## 2026-12-16 PR #185 Peer Review 处置（评审人：ypzyfl；裁决 Request changes → 已修复待复审）

评审结论：方向正确、1 个 blocker + 4 个 minor；确认 §⑤ 自审「方案与实现评估」**部分不成立**——
双 AI 评审与前三轮独立评审均未覆盖 Anthropic SDK 的凭据头形状，T3「多路径分支对称」实际未做。
处置：
1. **Blocker-1：Anthropic provider 下策略不生效——已补齐实现**。Anthropic SDK 把 `api_key`
   放在裸 `x-api-key` 头、不发 `Authorization`，原 `_bearer_key` 只认 Bearer 导致返回空串。
   现 `_bearer_key` 在无 `Authorization` 时回退读 `x-api-key` 裸值；`Authorization` 存在但非
   Bearer 不回退。新增单测与 hook 集成测试、test-plan T9，design §0.2/§1/D4/§3.1 同步修正。
2. **minor-1 文档引用路径**：`design.md` §0.5/§0.12 与 `self-review.md` 的 `queue_cancel.py`
   引用已补全为 `src/chrys/service/aixcoding/llm_queue/queue_cancel.py`。
3. **minor-2 测试与 test-plan 对齐**：补 T8（`extra_headers` 静态 token 仍让位）、H4
   （`test_raw_log_composition.py::test_raw_log_records_credential_rewritten_token`，钩子在
   raw 日志之前）、H5（既有 `Block` 策略仍拦截）；test-plan 行已标注对应用例。
4. **minor-3 `_log_degrade` 死代码疑点**：保留外层 fail-open 捕获与 `_log_degrade` 兜底，
   已补注释说明「helper 内部 suppress；外层捕获作为 fail-open 网，防 helper 未来改实现时漏兜」，
   现有 `test_broken_judgement_fails_open`（monkeypatch `is_internal_gateway` 抛错）依赖该路径。
5. **minor-4 回环归一化边界**：design D5 已写明回环为精确匹配，不含 `127.0.0.0/8` 其他地址、
   `0.0.0.0`、尾随点形式；方向 fail-open（与改动前一致）。
