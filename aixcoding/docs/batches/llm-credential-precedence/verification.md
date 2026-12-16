# 验证记录：自定义模型凭据的内网网关优先级（llm-credential-precedence）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。命令在 macOS、Python 3.14 开发机、分支 `fix/llm-credential-precedence` 实际执行；失败项如实记录。

## 2026-12-14 定制行为测试

```sh
uv run pytest aixcoding/tests/llm_call_interception/test_credential_policy.py -q -n 0 -p no:cacheprovider --basetemp=/tmp/chrys_cred_final2_...
```

结果：**33 passed in 2.36s**。

覆盖：`is_internal_gateway` 的 tier/catalog/update/回环四源判定与大小写、端口、IPv6、非法/空 URL 降级；`_bearer_key` 的 scheme 大小写、多空格、无值、非 Bearer；`apply_credential_policy` 判定矩阵（内网+auth+token→替换为 api_key / 内网+auth+无 token→拒绝 / 公网+auth→放行 / 非 auth→放行）；三源全失败的 detail 日志与降级放行；真实三源接入点的行为锚定（不 mock 被测符号）；拒绝异常在 hook 的 `_handle_request` try/except 之外不被吞、请求零次到达 transport；来源日志不记凭据值；降级 fail-open 方向。

## 2026-12-14 完整定制套件

```sh
uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q -n 0 -p no:cacheprovider --basetemp=/tmp/chrys_custom_final_...
```

结果：**1770 passed, 49 skipped, 6 failed in 163.23s**。

6 项失败全部集中在 `aixcoding/tests/telemetry/test_binary_cd.py::test_resource_package_preserves_binary_and_build_facts[...]`（native-linux/macos/windows、binary-linux/macos/windows），原因均为环境缺命令：`bash: line 6: sha256sum: command not found`（macOS 默认无 `sha256sum`），与本次改动无关；这 6 例在未改动的基线机器上同样失败。本次涉及的拦截层全部测试通过，无回归。

## 2026-12-14 Lint 与格式

```sh
uv run ruff check --no-fix src/chrys/service/aixcoding/llm_call_interception/credential_policy.py src/chrys/service/aixcoding/llm_call_interception/hooks.py src/chrys/service/aixcoding/llm_call_interception/interceptor.py aixcoding/tests/llm_call_interception/test_credential_policy.py
uv run ruff format --check src/chrys/service/aixcoding/llm_call_interception/credential_policy.py src/chrys/service/aixcoding/llm_call_interception/hooks.py src/chrys/service/aixcoding/llm_call_interception/interceptor.py aixcoding/tests/llm_call_interception/test_credential_policy.py
```

结果：Ruff **All checks passed**；Format **4 files already formatted**。

## 2026-12-14 类型检查

```sh
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
uv run ty check --error-on-warning --python-platform win32 src/chrys
```

结果：三平台均 **All checks passed**（详见本报告对应节的实际输出）。

## 2026-12-14 上游 diff 与定制点对账

```sh
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_aixcoding_cli HEAD)"
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check_r2_diff: OK`（零上游改动，符合路线 A「HTTP 拦截层、零上游」）；`gen_customizations: check OK — 161 registration row(s) / 248 marker(s) across 28 design(s), 27 retired id(s), 0 warning(s)`。

说明：定制定点本批无需登记——`gen_customizations.scan_markers` 只扫 `iter_upstream_files`，定制包 `src/chrys/*/aixcoding/` 内的 R3 marker 不进登记系统（已读 `iter_upstream_files` / `scan_markers` 源码确认）。design §5 已据此改为「无需登记」。

## 2026-12-14 统一验证入口（verify.py）

```sh
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/service/aixcoding/llm_call_interception/credential_policy.py src/chrys/service/aixcoding/llm_call_interception/hooks.py src/chrys/service/aixcoding/llm_call_interception/interceptor.py aixcoding/tests/llm_call_interception/test_credential_policy.py
```

结果：**未作为通过证据**。`verify.py` 委托的 xdist 并行 pytest 在本沙箱创建默认 basetemp 时触发 `FileExistsError: pytest-of-unknown`（sandbox shim 的 `mkdir(exist_ok)` 缺陷）；注入 `--basetemp` 后委托任务死锁（运行 78 分钟无进展，已终止）。这是验证环境缺陷，非代码问题。已用上文「定制行为测试」（等价 smart 范围）+「完整定制套件」（等价 custom 全量）两条命令覆盖 `verify.py` 的两个子序列，各自串行 + 独立 basetemp 实际执行。

## 2026-12-14 文档校验

```sh
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
```

结果：`check_docs.py` 默认校验 **OK**。`check_docs.py --closure` 需本批 `self-review.md` 状态为「已确认」——按 R10 该头部只能由责任人本人编辑，AI 不得代填；两件必需文件已补齐，剩余签认待责任人完成（不阻断本分支的测试与交付）。

## 2026-12-15 评审复核与收尾

- **独立评审复核**（评审对象 `1208aae1`，基线 `fa1c14c6`）：结论「通过、无 blocker」，4 项 minor。责任人裁决：4 项均记为已接受偏差，不改 design 正文、不改代码；处理记录追加在 `self-review.md`（2026-12-15 节）。
- **责任人签认** `self-review.md`（状态→已确认，确认日期 2026-12-15）。
- **补占位符用例**（需求验收第 6 项，此前无自动化锚定）：`aixcoding/tests/llm_call_interception/test_credential_policy.py` 新增
  - `test_env_placeholder_api_key_is_resolved_then_installed_into_token`（真实 `_resolve_profile_api_key` + `{{ENV_VAR}}`）；
  - `test_command_placeholder_api_key_handle_passes_through_bare`（`{{!command}}` 解析为 handle，不执行命令；实际换 token 由 `CommandCredentialAuth` 在 hook 之下完成）。
- **复跑**：

```sh
uv run pytest aixcoding/tests/llm_call_interception/test_credential_policy.py -q -n 0 -p no:cacheprovider
uv run ruff check --no-fix aixcoding/tests/llm_call_interception/test_credential_policy.py
uv run ruff format --check aixcoding/tests/llm_call_interception/test_credential_policy.py
uv run python aixcoding/tools/check_docs.py --closure
```

结果：**35 passed in 4.44s**（原 33 + 新增 2）；Ruff **All checks passed**、**1 file already formatted**；
`check_docs --closure` **OK**（此前唯一错误「draft decision/review document is forbidden by closure」随签认消除）。

- **需求验收单勾选**：`requirements.md` 8 项已逐条核对并勾选；两条带注偏差（`login` 来源无正向日志、`verify.py` 环境缺陷改用等价命令）已在文中注明并见 `self-review.md` / 上文。

## 2026-12-16 责任人调整：token 头取值规则与去掉未登录限制

调整内容：模型请求头 `token` 取值规则改为「有自定义 `api_key` 优先取 `api_key` 对应值，
否则取登录 token」；去掉未登录发送限制（原来没有该限制）。实现改动：
- `credential_policy.py`：`apply_credential_policy` 只做内网判定 + 取 Bearer 裸 key + 写入
  `token` 头，不再判断登录态、不再抛阻断错误；fail-open 不变。
- `interceptor.py`：移除仅用于未登录拒绝的 `raise_credential_block` 与文案常量。
- `hooks.py`：调用保持不变（`request_hook` 内、`stamp_client_headers` 之前）。
- `test_credential_policy.py`：未登录用例改为断言 `token == api_key` 且请求送达 transport
  （替换原拒绝用例），移除 OpenAIError 依赖。

```sh
uv run pytest aixcoding/tests/llm_call_interception/test_credential_policy.py -q -n 0 -p no:cacheprovider --basetemp=/tmp/chrys_cred_adj_...
uv run ruff check --no-fix src/chrys/service/aixcoding/llm_call_interception/credential_policy.py src/chrys/service/aixcoding/llm_call_interception/hooks.py src/chrys/service/aixcoding/llm_call_interception/interceptor.py aixcoding/tests/llm_call_interception/test_credential_policy.py
uv run ruff format --check src/chrys/service/aixcoding/llm_call_interception/credential_policy.py src/chrys/service/aixcoding/llm_call_interception/hooks.py src/chrys/service/aixcoding/llm_call_interception/interceptor.py aixcoding/tests/llm_call_interception/test_credential_policy.py
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_aixcoding_cli HEAD)"
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：目标测试 **34 passed**；Ruff **All checks passed**；Format **4 files already formatted**；
`check_docs` / `check_docs --closure` **OK**；`check_r2_diff: OK`（零上游 diff）；
`gen_customizations --strict` **OK**。

## 2026-12-16 独立评审处置后的复验

按独立评审处置：回退 mock 明文日志改动（恢复打码）、补反转依据、`self-review.md` 追加评审处理记录。
mock 回退后 `aixcoding/mock/` 相对 HEAD 无 diff；目标测试与 mock 契约测试复跑：

```sh
uv run pytest aixcoding/tests/llm_call_interception/test_credential_policy.py aixcoding/tests/mock/test_model_catalog_server.py -q -n 0 -p no:cacheprovider
uv run ruff check --no-fix aixcoding/ src/chrys/service/aixcoding
uv run ruff format --check aixcoding/ src/chrys/service/aixcoding
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_iCode HEAD)"
```

结果：目标测试 + mock 契约测试 **59 passed, 2 skipped**；Ruff **All checks passed**；
Format **650 files already formatted**；`check_docs --closure` **OK**；`check_r2_diff: OK`
（零上游 diff）；`aixcoding/mock/` 相对 HEAD 零 diff。design 头部确认日期由责任人更新为
2026-12-16；按 `DEVELOPMENT.md:106` R10 分档（仅 R2 清单变更须重签，本批 R2 清单未变、零上游）
正文修改无需重签，评审 design 重签 blocker 已撤回。

## 2026-12-16 PR #185 Peer Review 修复复验

Peer Review（Request changes：1 blocker + 4 minor）处置后：补齐 Anthropic `x-api-key` 凭据通道
（blocker-1）、补 T8/H4/H5 测试、补全文档引用路径与 D5 回环精确匹配说明、为 `_log_degrade`
外层 fail-open 兜底加保留理由注释。

```sh
uv run pytest aixcoding/tests/llm_call_interception/test_credential_policy.py aixcoding/tests/llm_call_interception/test_raw_log_composition.py aixcoding/tests/mock/test_model_catalog_server.py -q -n 0 -p no:cacheprovider
uv run ruff check --no-fix aixcoding/ src/chrys/app/aixcoding src/chrys/orchestration/aixcoding src/chrys/service/aixcoding src/chrys/kernel/aixcoding
uv run ruff format --check aixcoding/ src/chrys/app/aixcoding src/chrys/orchestration/aixcoding src/chrys/service/aixcoding src/chrys/kernel/aixcoding
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/check_r2_diff.py --base "$(git merge-base origin/main_iCode HEAD)"
uv run python aixcoding/tools/gen_customizations.py --strict
uv run ty check --error-on-warning --python-platform darwin src/chrys/service/aixcoding
uv run python -m compileall -q src/chrys/service/aixcoding
```

结果：目标测试 + raw 日志测试 + mock 契约测试 **74 passed, 2 skipped**（其中凭据优先级与
raw 日志 49 passed）；Ruff **All checks passed**；Format **650 files already formatted**；
`check_docs --closure` **OK**；`check_r2_diff` **OK**（零上游 diff）；
`gen_customizations --strict` **OK**；`ty`（darwin）**All checks passed**；`compileall` OK。
