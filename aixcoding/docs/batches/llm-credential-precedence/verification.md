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
