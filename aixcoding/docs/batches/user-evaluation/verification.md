# 验证记录：用户评价弹窗（user-evaluation）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。

说明：本机 `uv run` 不可用（PATH 中先找到 Python 2.7），以下命令均直接调用 `.venv/bin/`
下的工具。沙箱内 pytest 无法创建默认系统临时目录，需显式传 `--basetemp`；该目录在验证
结束后已删除。

## 2026-12-08 实施完成首轮机器验证

- 本批次测试（6 个文件，92 个用例）：

  ```
  $ .venv/bin/pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py \
      --basetemp=.pytest_tmp/eval -q -p no:cacheprovider
  92 passed in 6.41s
  ```
  （`test_evaluation_client` 24、`test_evaluation_dialog` 21、`test_evaluation_flow` 19、
  `test_evaluation_rules` 12、`test_evaluation_state` 6、`tests/mock/test_evaluation_server` 10。
  流程测试使用真实的 `LoginSession` 配合 `httpx.MockTransport`，并以真实的
  `TurnFinalizer._run_success_callback` 锚定回调触发条件。）

- 全量 aixcoding 定制测试：

  ```
  $ .venv/bin/pytest aixcoding/tests -m "not integration and not gc_calibration" \
      --basetemp=.pytest_tmp/full -q -p no:cacheprovider
  7 failed, 1488 passed, 47 skipped in 95.84s
  ```
  7 个失败全部与本批次无关，逐一核实如下：
  - `tests/telemetry/test_binary_cd.py::test_resource_package_preserves_binary_and_build_facts`
    （6 个参数化用例）：被测脚本执行 `sha256sum`，报 `bash: line 6: sha256sum: command not found`
    （退出码 127）。本机 `command -v sha256sum` 无结果，仅有 `/usr/bin/shasum`。环境缺少
    coreutils，与本批次零交集。
  - `tests/internal_installer/test_install_internal_mirror_scripts.py::test_install_sh_normal_install_has_no_legacy_brand_output`
    （1 个）：断言安装输出不含 `iCode`，而输出里带出了临时 HOME 的绝对路径
    `…/iCode/.pytest_tmp/f/…/home/.bashrc`（仓库目录名为 `iCode`）。把 `--basetemp` 换到
    仓库外复跑：

    ```
    $ .venv/bin/pytest "aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py::test_install_sh_normal_install_has_no_legacy_brand_output" \
        --basetemp=/tmp/ue_installer_probe -q -p no:cacheprovider -n 0
    1 passed in 1.93s
    ```
    结论：由「临时目录放在仓库内」这一验证方式引起，不是产品缺陷。

- 首轮全量运行时曾出现 4 个收集错误（`import file mismatch`），已定位并修复：
  `aixcoding/tests` 下没有 `__init__.py`，pytest 要求测试文件基名全仓唯一，而本批次最初的
  `test_client.py`、`test_dialog.py`、`test_flow.py`、`test_state.py` 与
  `tests/auto_update/` 同名。已将本批次 5 个文件统一改名为 `test_evaluation_*.py`（与
  `tests/auth/test_auth_*.py` 的主题前缀约定一致），并同步 test-plan.md。改名后收集错误消失。

- 静态检查（本批次新增与改动的 18 个 Python 文件）：

  ```
  $ .venv/bin/ruff check <本批次全部 Python 文件>
  All checks passed!
  $ .venv/bin/ruff format --check <同上>
  18 files already formatted
  $ .venv/bin/python -m ty check --error-on-warning --python-platform {linux,darwin,win32} <本批次文件>
  ```
  三平台均通过。

- 分层守卫与导入边界：

  ```
  $ .venv/bin/pytest tests/architecture/test_layering.py    → 223 passed
  $ .venv/bin/python aixcoding/tools/check_import_boundaries.py    → OK
  ```

- 上游改动门禁（基线 `HEAD`）：

  ```
  $ .venv/bin/python aixcoding/tools/check_r2_diff.py --base HEAD
  check_r2_diff: unauthorized upstream change(s):
    ERROR .trae/rules/git-commit-message.md
  $ .venv/bin/python aixcoding/tools/check_r3_markers.py --base HEAD
  check_r3_markers: base=HEAD upstream_changed=2 marker_checked=2 exempt=3
    ERROR .trae/rules/git-commit-message.md: upstream diff adds 9 content line(s) with no AIxCoding marker comment (R3)
  ```
  两条报错指向同一个文件 `.trae/rules/git-commit-message.md`：这是工作树里原本就存在的
  未跟踪文件，不是本批次的改动。本批次唯一改动的上游文件 `src/chrys/app/tui/app.py`
  通过两项检查（2 个接线点、2 个标记）。

- 定制点对账：

  ```
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
  gen_customizations: check OK — 148 registration row(s) / 227 marker(s) across 27 design(s), 27 retired id(s), 0 warning(s)
  ```

- 治理文档检查：

  ```
  $ .venv/bin/python aixcoding/tools/check_docs.py
  ERROR aixcoding/docs/standards/adr/user-evaluation--minimal-wiring-and-turn-source.md: 确认日期 '2026年12月08日' does not match YYYY-MM-DD
  ERROR aixcoding/docs/batches/user-evaluation/design.md: 确认日期 '2026年12月08日' does not match YYYY-MM-DD
  check_docs: FAILED with 2 error(s)
  ```
  两个错误都是签认日期的格式，签认字段只能由责任人本人修改，待其改为 `2026-12-08`。

- mock 端到端冒烟：登录 mock 签发的 token 提交评价返回 200；伪造 token 返回 401。

- 用户手册：曾新增中英文页面和 `index.yaml` 条目，并核对过索引无缺失页面；2026-12-08
  责任人裁决本批次不更新用户手册，相关页面和条目已删除，见「撤销用户手册改动」一节。

- Smart Test（上游受影响测试，基线为当前工作树）：

  ```
  $ PYTEST_ADDOPTS="--basetemp=.pytest_tmp/smart -p no:cacheprovider" \
      .venv/bin/python aixcoding/tools/verify.py --upstream-smart --paths src/chrys/app/tui/app.py
  Smart Test selected 544 pytest target(s)
  tests         73 failed, 16020 passed, 41 skipped, 3 warnings, 3 errors (exit 1)
  architecture  not run: the suite above failed
  ```
  16020 个通过。76 个失败/错误**没有一个落在评价代码或两个接线点上**，按堆栈逐类归因
  如下（三分类判定：均与本次变更无关，属验证环境所致）：
  - 68 个（55 个 `IsADirectoryError` + 13 个 `FileExistsError`）：测试在准备或清理阶段调用
    `Path.rmdir()` / 删除目录，被 CodeBuddy 沙箱的删除保护层拒绝，堆栈止于
    `…/sandbox-center-runtime-kit/shim/sitecustomize.py` 的 `_safe_path_rmdir` → `_try_trash`，
    报 `rm returned EISDIR (is a directory)`。涉及 `test_missing_working_dir`、
    `test_workspace_picker_actions`、`test_approvals`、`test_app_startup` 等 18 个文件。
    其中 `tests/app/tui/behaviors/test_app_startup.py` 的 6 个用例失败于第 1409/1516 行的
    `primary.rmdir()`，此时应用尚未启动，未到达 `_prepare_main_screen`。
  - 6 个：`--basetemp` 被迫放在仓库内。`tests/app/tui/test_git_branch.py` 2 个用例期望非 git
    目录的分支为空，实际读到本仓库分支 `feature/evaluation`；`test_workflow_chrome.py` 1 个
    用例的路径断言同理；`tests/app/tui/i18n/test_pseudo_locale.py` 3 个用例在准备阶段报
    `Pseudo-catalog output must be outside the repository root`。
  - 1 个：`['Work', 'work'] == ['Work']`（大小写不敏感的文件系统所致的可能性大，未单独复跑确认）。
  **本项未能得到干净的通过结果**：上述环境因素消除前（关闭沙箱后在本机终端运行，并使用
  默认的系统临时目录），Smart Test 不能作为本批次的通过证据。完整输出曾保存在
  `.pytest_tmp/smart.out`（约 490 KB，已随临时目录删除，关键内容已摘录于此）。

## 与签认清单的偏差（责任人已裁决，见下节）

上游接线实际为**每处 5 行、共 10 行**，design.md R2 清单签认时写的是每处 4 行、共 8 行。
多出的 2 行都是空行：`ruff format` 要求 `with` 块内的惰性导入语句之后留一个空行。
`git diff --stat -- src/chrys/app/tui/app.py` 为 `1 file changed, 10 insertions(+)`，
未删除、未修改任何现有行。接线位置、标记注释和调用方式与清单一致。

## 2026-12-08 评审 P1 处置（上游接线行数）及复验

- 能否压回每处 4 行：用 `ruff format --diff` 对同一段代码的 4 种排列做了探测——
  ①导入后直接调用；②`import x as y` 形式；③标记注释放在导入与调用之间；④标记注释放在
  导入之前。4 种排列都被格式化工具在惰性导入之后插回 1 个空行：

  ```
  === variant a/b/d/e
  +          ← ruff format 重新插入的空行
  ```

  结论：在「导入和调用整体捕获异常」这一签认形态下，每处 5 行是能通过格式检查的最小行数。
  `__import__` 写法虽为 4 行，但类型检查器无法分析，未采用。
- 责任人裁决：批准按每处 5 行、共 10 行修订。
- 文档修订：`design.md`（方案概述及修订记录、流程图两处、备选方案对比、R2 清单两行与
  合计、R1 逐行归属、定制点登记、回滚方式、ADR 判定②）和 ADR「后果」中的行数表述
  由 4 行/8 行改为 5 行/10 行。代码未改动。
- 复验：

  ```
  $ .venv/bin/ruff format --check src/chrys/app/tui/app.py     → 1 file already formatted
  $ .venv/bin/ruff check src/chrys/app/tui/app.py               → All checks passed!
  $ .venv/bin/python aixcoding/tools/check_r2_diff.py --base HEAD
    approved: src/chrys/app/tui/app.py (changed)      ← 本批次唯一上游文件通过
    ERROR .trae/rules/git-commit-message.md           ← 非本批次文件（评审 P3）
  $ .venv/bin/python aixcoding/tools/check_r3_markers.py --base HEAD
    base=HEAD upstream_changed=2 marker_checked=2     ← 2 个接线点的标记均通过
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
    check OK — 148 registration row(s) / 227 marker(s) across 27 design(s), 27 retired id(s), 0 warning(s)
  ```

- 未闭环部分：design.md 与 ADR 的正文已修订，按其头部的签认规则需由责任人本人重签；
  同时把确认日期改为 `2026-12-08`。重签前 `check_docs.py` 仍报 2 个日期格式错误。

## 2026-12-08 评审 F1–F5 处置后的复验

处置内容见 self-review.md「独立评审轮 1」。本轮改动的文件：`state.py`、`flow.py`（仅注释）、
`dialog.py`（删除 `score_hints`）、`client.py`（仅说明文字）、3 个测试文件，以及 design.md、
requirements.md、test-plan.md。

- 本批次测试（新增 4 个状态读取日志用例，并为 1 个现有用例增加断言）：

  ```
  $ .venv/bin/pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py \
      --basetemp=.pytest_tmp/eval -q -p no:cacheprovider
  96 passed in 4.62s
  ```
  （上一轮为 92 个：`test_evaluation_state.py` 6 → 10。）

- 静态检查：

  ```
  $ .venv/bin/ruff check <定制目录两个 + aixcoding/tests/evaluation>     → All checks passed!
  $ .venv/bin/ruff format --check <同上>                                  → 全部已格式化
  $ .venv/bin/python -m ty check --error-on-warning --python-platform {linux,darwin,win32} \
      src/chrys/service/aixcoding/evaluation src/chrys/app/aixcoding/tui/evaluation
                                                                      → 三平台 All checks passed!
  $ .venv/bin/pytest tests/architecture/test_layering.py                → 223 passed
  $ .venv/bin/python aixcoding/tools/check_import_boundaries.py         → OK
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
      check OK — 148 registration row(s) / 227 marker(s) across 27 design(s), 27 retired id(s), 0 warning(s)
  $ .venv/bin/python aixcoding/tools/check_r3_markers.py --base HEAD
      base=HEAD upstream_changed=2 marker_checked=2（本批次两个接线点通过；对 `.trae/` 文件的报错同前，评审 P3）
  $ .venv/bin/python aixcoding/tools/check_docs.py
      2 个错误，均为确认日期格式（同前，评审 P2）
  ```

- 本轮未重跑：全量定制测试与 Smart Test。本轮没有改动上游文件；这两项最近一次的结果见前文各节。

## 2026-12-08 评价弹窗改为最高显示优先级（评审 F2 的责任人裁决）

改动文件：`flow.py`（删除等待逻辑）、`test_evaluation_flow.py`、design.md、requirements.md、
test-plan.md。

- 可行性探测（用真实的 `EvaluationDialog`）：界面已有一个模态屏幕时压入评价弹窗，屏幕栈为
  `['Screen', 'Other', 'EvaluationDialog']`；按 Esc 后为 `['Screen', 'Other']`，下层弹窗重新
  位于最上层。
- 本批次测试（删除 2 个「等待/超时」用例，新增 1 个「直接显示在最上层」用例）：

  ```
  $ .venv/bin/pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py \
      --basetemp=.pytest_tmp/eval -q -p no:cacheprovider
  95 passed in 5.24s
  ```

- 静态检查：

  ```
  $ .venv/bin/ruff check src/chrys/app/aixcoding/tui/evaluation aixcoding/tests/evaluation
      Found 1 error (1 fixed, 0 remaining).   ← 自动移除了随旧测试失去用途的导入
      All checks passed!                      ← 修复后复跑
  $ .venv/bin/ruff format --check <同上>      → 8 files already formatted
  $ .venv/bin/python -m ty check --error-on-warning --python-platform {linux,darwin,win32} \
      src/chrys/app/aixcoding/tui/evaluation src/chrys/service/aixcoding/evaluation
                                           → 三平台 All checks passed!
  ```

## 2026-12-08 撤销用户手册改动（责任人裁决：本批次不更新用户手册）

- 删除 `aixcoding/manual/zh-Hans/guides/daily-use/evaluation.md` 和
  `aixcoding/manual/en/guides/daily-use/evaluation.md`；`aixcoding/manual/index.yaml` 中移除
  `evaluation` 条目，文件恢复为与基线一致。
- 验证：

  ```
  $ git diff HEAD --stat -- aixcoding/manual          → 无输出（手册目录与基线一致）
  $ git ls-files --others --exclude-standard -- aixcoding/manual   → 无输出（无残留的未跟踪文件）
  $ grep -rn "daily-use/evaluation" <仓库内 md/yaml/py/toml>        → 无结果（无悬空引用）
  $ .venv/bin/pytest tests/foundation/test_documentation.py         → 11 passed
  ```

- 文档同步：requirements 的目标、A22 和裁决表，design 的新增文件表和回滚方式，test-plan 的
  A22 行，plan 与本文档中关于手册的表述，均改为「不更新用户手册」并注明裁决日期。
- 注意：两个手册页面此前已被暂存，工作区删除后暂存区里仍是新增状态，需要责任人在提交前
  执行 `git add -A aixcoding/manual`（或 `git rm --cached` 这两个文件）使暂存区与工作区一致。
  AI 未执行任何 git 写操作。

## 2026-12-08 签认与评审收敛后的文档闭环检查

责任人重签 design.md 与 ADR（确认日期 `2026-12-08`）、签认 self-review.md，并告知评审 AI
复审完成之后：

```
$ .venv/bin/python aixcoding/tools/check_docs.py --closure
check_docs: scanned 36 ADR(s), 58 design(s), 57 self-review(s) under aixcoding/docs
check_docs: OK
```

R2/R3 检查此时仍只对 `.trae/rules/git-commit-message.md` 报错。责任人已裁决该目录留在
本地、不提交；它不在暂存区内，不属于本批次。

## 2026-12-08 责任人在本机终端复跑 Smart Test（关闭沙箱）

责任人提供了输出截图，**汇总行未截到**，因此失败总数未知。截图可见 3 个失败，均为带严格
时间限制的测试：

| 用例 | 失败信息 | 时间限制 |
|---|---|---|
| `tests/app/tui/screens/main/test_diff_preview_counting.py::test_exit_does_not_join_a_running_count` | 子进程 15 秒超时（`subprocess.TimeoutExpired`） | 子进程上限 `ENGINE_TURN_TIMEOUT = 15.0` 秒，且要求退出在 3 秒内完成 |
| `tests/app/tui/screens/test_diff_quote.py::test_title_keeps_the_version_and_line_and_elides_only_the_path` | 标题断言失败（`AssertionError`） | — |
| `tests/app/tui/screens/test_dialog_late_reports.py::test_a_page_the_user_opens_as_the_app_exits_renders_nothing`（截图只拍到部分参数化用例） | 「diff code ready」5 秒内未满足 | 5 秒 |

开发 AI 一侧的排查：

- 这 3 个用例在本机沙箱内单独运行（含参数化共 83 个）**全部通过**：
  `83 passed, 3 warnings in 9.13s`。
- 此前沙箱内的完整 Smart Test 中这 3 个用例也是通过的（当时的失败清单里没有它们）。
- 这 3 个用例不经过评价代码：评价流程在 pytest 下（含子进程，环境变量被继承）不启动；
  用例本身测的是差异预览的计数、标题渲染和退出时的页面行为。
- 结论：**与评价功能的关联未得到证实，但也未被排除**。三者都对负载敏感，在全量并行运行、
  机器繁忙时容易出现超时；这符合「单独运行通过、全量运行失败」的表现，但没有做对照实验
  （在未改动的代码上用同样条件重跑）。
- 待补：完整的汇总行（通过/失败/跳过数）；在本机单独重跑这 3 个用例看是否通过。若单独
  运行仍失败，或失败清单里出现评价相关的用例，需要进一步排查。

补记（同日，责任人补充截图）：

- 完整汇总行：

  ```
  tests         2 failed, 16125 passed, 10 skipped, 3 warnings (exit 1)
  architecture  not run: the suite above failed
  ```
- 责任人在本机单独重跑上述 3 个用例：`83 passed, 3 warnings in 10.44s`。
- 三分类判定：2 个失败用例在责任人的机器和开发 AI 的沙箱内单独运行均通过，此前沙箱内的
  全量运行也通过；它们不经过评价代码，且带有严格的时间限制（15 秒子进程上限、3 秒退出
  上限、5 秒等待上限）。**判为全量并行运行时的负载问题，与本变更无关。** 未做对照实验
  （在未改动的代码上以相同条件重跑），这是该项结论的局限。
- 该项与 A21–A24 等本批次验收标准的对应关系不变；本批次自身的 95 个用例全部通过。

## 2026-12-09 架构检查（Smart Test 因上述失败未执行的部分，本地补跑）

- 首次运行 `tests/architecture`：`2 failed, 1346 passed`。
  - `test_trajectory_wait_inventory.py::test_wait_manifest_matches_source`：**与本变更有关**。
    报 `unclassified wait nodes: chrys.service.aixcoding.evaluation.client:_post:1, submit:1–3`。
    原因是 `src` 下新增的等待节点必须登记在
    `tests/architecture/trajectory_wait_manifest.json`，实施首轮验证没有运行架构测试，因此遗漏。
    处置：经责任人批准，用守护命令机械刷新该清单（仅新增评价模块的 10 行，重复执行结果不变），
    并把它补入 design.md 的 R2 表。
  - `test_chrys_test.py::test_explicit_path_outside_repository_is_rejected`：与本变更无关。
    开发 AI 把 pytest 的临时目录放在仓库内，测试所用的「仓库外路径」实际位于仓库内，断言
    自然不成立；改用仓库外的 `--basetemp` 复跑：`1 passed`。
- 处置后复验：

  ```
  $ .venv/bin/python -m tests.support.trajectory_wait_inventory     → 刷新清单，+10 行
  $ .venv/bin/pytest tests/architecture/test_trajectory_wait_inventory.py tests/architecture/test_layering.py
      280 passed in 26.11s
  $ .venv/bin/python aixcoding/tools/check_r2_diff.py --base HEAD
      approved: src/chrys/app/tui/app.py (changed)
      approved: tests/architecture/trajectory_wait_manifest.json (changed)   ← 已在仓库的批准登记中
      ERROR .trae/rules/git-commit-message.md                                ← 非本批次
  $ .venv/bin/python aixcoding/tools/check_r3_markers.py --base HEAD
      upstream_changed=3 marker_checked=2 exempt=3      ← 清单为生成物，属豁免
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
      check OK — 148 registration row(s) / 227 marker(s), 0 warning(s)
  ```

## 2026-12-09 真实应用对接 mock 的端到端冒烟（脚本化，辅助人工验证步骤 4、5）

用真实应用（`make_chrys_app`）、真实的登录会话（内存凭证后端、真实 `httpx` 客户端）、
真实的评价流程和弹窗控件，向本机 mock 发出真实 HTTP 请求。`HOME` 指向临时目录，状态文件
不触碰真实用户目录。状态文件预先置为「已做过首次检查、已完成 4 轮」，随后调用上游回调
实际调用的 `note_completed_turn()` 记录第 5 轮。

结果：

```
dialog shown on top of the real app: True ['Screen', 'MainScreen', 'EvaluationDialog']
submit disabled before filling: True
submit disabled after filling: False
dialog closed after submit: True
state after submit: suppress in 14.00 days; turns=5
mock 日志：evaluation accepted: satisfaction=9 efficiency=8 engagement=52
```

另：用登录 mock 签发以外的 token 提交，mock 返回 HTTP 401；本地环境的接口地址解析为
`http://localhost:7777/csas/web/evaluation/add`。弹窗截图（80×24）导出在
`/tmp/user-evaluation-dialog.svg`（临时文件，不在仓库内）。

**该项的局限**：第 5 轮是通过调用上游回调所调用的函数模拟的，不是模型真实完成一轮回答；
「真实完成 5 轮对话后弹出」以及界面与设计稿是否一致，仍需人工验证步骤 4 确认。

## 2026-12-09 提交前的最终状态

- 责任人告知：已重签 design.md（确认日期 `2026-12-09`，对应 R2 表新增等待节点清单一行），
  已执行人工验证步骤 1–9，并已重新暂存全部改动。
- **人工验证的结果明细未提供给开发 AI**：各步骤是否通过、有无异常，请责任人补充在本节
  （test-plan 约定「结果记入 verification.md」）。
- 提交前的最终确认（针对暂存的代码）：

  ```
  $ .venv/bin/pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q
  95 passed in 7.32s
  $ .venv/bin/ruff check <本批次全部 Python 文件>      → All checks passed!
  $ .venv/bin/ruff format --check <同上>               → 13 files already formatted
  $ .venv/bin/python aixcoding/tools/check_docs.py --closure
  check_docs: OK
  $ git diff --stat                                    → 无输出（暂存区与工作区一致）
  ```

- 尚未提交。`.trae/` 目录按责任人裁决保留在本地，不在暂存区内。

## 2026-12-09 人工验证发现评分按钮不可见（界面修复及复验）

- 现象：责任人在本机终端的人工验证中发现「满意度、效率提升看不清」，截图显示两行的
  1–10 评分按钮完全不可见。此前 `test_dialog_fits_a_small_terminal` 等用例只断言控件存在、
  可点击、不超出屏幕，没有检查渲染出来的文字，因此未发现。
- 根因（两个，均已确认）：
  1. `_ScoreRow > Button` 的高度被压成 1 行，而应用主题给扁平按钮加了边框，按钮仅有的一行
     被边框占满，数字不渲染。
  2. 应用自带主题（`chrys`、`chrys-legacy`、`chrys-ansi`）中，扁平默认按钮的前景色
     `tui-button-default-foreground` 为 `#000000`，底色为 `#1C1C1C`，黑字压在深色底上不可读。
- 修复（`src/chrys/app/aixcoding/tui/evaluation/dialog.py`，不涉及上游文件，R2 清单不变）：
  - 评分按钮改为普通按钮（去掉 `flat=True` 和 `variant="default"`），与「关闭」按钮同样式，
    文字颜色随底色自适应。
  - 评分行高 3 行，按钮宽 5（「10」宽 6：Textual 固定在标签左右各留一格）。宽度取 4 时
    真实渲染会崩溃（`ValueError: range() arg 3 must not be zero`），故不采用。
  - 默认标签上不留空行，仅「效率提升评价」标题上方留 1 行（Textual CSS 不支持 `+` 相邻
    选择器，解析时报 `TokenError`，因此给该标题加了 id `eval-efficiency-label`）。弹窗高度
    由 25 行降为 23 行，80×24 下完整显示，提示文字不再被截断。
- 新增回归测试
  `test_evaluation_dialog.py::test_scores_render_as_readable_digits_in_every_app_theme`
  （本批次用例数 95 → 96）。在**真实应用**中检查（裸测试应用暴露不了上述两个问题）：
  弹窗不超出 80×24；两行评分的渲染文本含 1–10；在 `chrys*` 主题及 `textual-light`、
  `textual-dark` 下，未选中与选中两种状态的对比度均不低于 3.0。未采用 4.5 的原因：应用自身的
  普通按钮在 `solarized-dark` 主题下为 4.1，用 4.5 会比应用本身更严。
- 测试如何取得真实应用：首版直接导入上游 `tests.support.tui_app_harness.make_chrys_app`，
  被 `check_import_boundaries.py` 以 B1 拦下（根 `aixcoding/` 下的开发资产不得导入上游测试
  基础设施，允许读取和复制）。改为在测试文件内用产品模块组装 `ChrysApp`（本地 `_real_app`
  与两个惰性替身），与 `aixcoding/tests/tui/conftest.py` 的做法一致（ADR-0001：本目录不与
  `tests/support` 共享失效域）。
- 对照实验（一次性脚本在运行时打补丁，不改文件）：

  ```
  baseline                     → PASS
  评分行高改回 1               → FAIL ('eval-satisfaction', 1, '     …')   ← 评分行只剩空白
  评分按钮改回扁平             → FAIL ('chrys', 'unselected', 1.232)         ← 黑字压深底
  ```

- 对比度实测（未选中 / 选中）：

  | 主题 | 未选中 | 选中 |
  |---|---|---|
  | `chrys` | 14.69 | 4.29 |
  | `chrys-legacy` | 14.69 | 4.29 |
  | `textual-dark` | 12.63 | 5.11 |
  | `textual-light` | 11.56 | 6.36 |
  | `chrys-ansi` | 不适用（使用终端自身的前景色和透明底） | 4.29 |

- 修复后的门禁（针对当前工作区代码）：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=<仓库外目录>
  96 passed in 5.47s
  $ .venv/bin/ruff check <本批次 17 个 Python 文件>        → All checks passed!
  $ .venv/bin/ruff format --check <同上>                   → 17 files already formatted
  $ .venv/bin/python -m ty check --error-on-warning --python-platform <linux|darwin|win32> \
      src/chrys/service/aixcoding/evaluation src/chrys/app/aixcoding/tui/evaluation src/chrys/app/tui/app.py
      → 三个平台均 All checks passed!
  $ .venv/bin/python aixcoding/tools/check_import_boundaries.py    → OK
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
      → check OK — 148 registration row(s) / 227 marker(s), 0 warning(s)
  $ .venv/bin/python aixcoding/tools/check_r3_markers.py --base HEAD
      → 仅 .trae/rules/git-commit-message.md 报错（本地未跟踪目录，责任人裁决留在本地，非本批次）
  $ .venv/bin/python aixcoding/tools/check_r2_diff.py --base HEAD
      → 同上，仅该文件；本批次文件无违规
  ```

- **局限**：开发 AI 只能在无头环境中检查渲染文本和主题变量中的颜色值，看不到真实终端的
  显示效果。修复后的界面需责任人在本机终端重新验证（手工验证步骤 4）。
- 截图：修复后的弹窗（80×24）导出在 `/tmp/user-evaluation-dialog.svg`（临时文件，不在仓库内）。

### 2026-12-09 附：回归测试曾改写责任人本机的主题设置（已修复）

- 现象：责任人发现应用背景变成了白色（截图为浅色界面）。
- 原因：开发 AI 新增的回归测试在真实应用中逐个切换主题，而 `ChrysApp` 会把每次主题切换
  写回用户设置文件 `~/.chrys/settings.yaml`，且写入失败不报错。开发 AI 单独运行
  `aixcoding/tests/evaluation` 时没有隔离配置目录，责任人的主题设置被改成了测试最后切换的
  `textual-light`，之后启动的应用因此显示为浅色。
- 取证：只运行该回归测试，设置文件中的主题由 `chrys-ansi` 变为 `textual-light`（受控运行，
  当时文件已被开发 AI 的颜色探针误写为 `chrys-ansi`）。
- 修复：在该测试文件中增加自动生效的隔离，把真实应用的配置目录指向测试的临时目录，做法与
  上游 `tests/conftest.py` 相同（上游的隔离在单独运行 `aixcoding/tests` 时不会加载）。
- 复验：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=<仓库外目录>
  96 passed in 7.66s
  运行前后对 ~/.chrys 逐文件比对修改时间和大小：无变化
  主题写入落在测试临时目录的 platform-config/settings.yaml（textual-light）
  ```

- 对责任人本机的影响与处置：`~/.chrys/settings.yaml` 及其备份中的主题已由开发 AI 恢复为
  `chrys`（应用默认主题，也是当日早些时候文件中的值）。如果责任人原本使用的是其它主题，
  需在设置中重新选择。
- 遗留：开发 AI 的诊断脚本也用了未隔离的真实应用，曾把该文件误写为 `chrys-ansi`，已一并恢复。
  `ty` 检查该测试文件（不在项目检查范围内）剩余 3 条诊断，均为沿用上游测试工厂写法的
  类型忽略注释，未处理。

## 2026-12-09 人工验证提出的界面调整：表单间距与必填提示

- 责任人的反馈（附截图，红框圈出弹窗下半部分）：① 表单间距需要调整；② 必填项未填写完整时，
  需要在文本框下方增加提示。
- 约束：弹窗必须完整显示在 80×24 的终端里（调整前 23 行），直接增加空行和提示行会超出。
- 调整（`src/chrys/app/aixcoding/tui/evaluation/dialog.py`，不涉及上游文件）：
  - **评分按钮由 3 行减为 2 行**：去掉顶部的横线，保留数字和下方的横线，腾出 2 行。
    选中项的高亮不变。
  - **间距**：「使用 AI 后，工作时间分配更倾向于哪一类」标题和「评价补充」标题上方各留
    1 行空行，与两组评分之间的间距一致。
  - **必填提示**：文本框下方固定 1 行。未填完时显示
    「必填项未填写：满意度评价、效率提升评价、工作时间分配」，只列出还缺的项；全部填完后
    该行清空，作为与底部按钮的间隔，弹窗高度保持不变。
  - 调整后弹窗为 24 行（80×24 下正好占满），62 列宽的窄窗口下同样完整显示。
- 调整中发现并修复的问题：评分按钮减为 2 行后，鼠标悬停或按下某个数字时该数字会消失。
  原因是 Textual 自带的悬停和按下状态规则会重新加上顶部横线，占掉唯一的内容行。已为悬停、
  聚焦、按下三种状态显式去掉顶部横线。
- 测试：新增 `test_required_hint_lists_the_fields_still_to_fill`；回归测试
  `test_scores_render_as_readable_digits_in_every_app_theme` 增加悬停和按下两种状态的数字检查。
  本批次用例数 96 → 97。
- 对照实验（一次性脚本在运行时打补丁，不改文件；配置目录已隔离到临时目录）：

  ```
  baseline                      → PASS
  去掉悬停/按下状态的规则       → FAIL ('hovered', 'eval-satisfaction', 5, '… ▔▔▔▔▔ …')
  恢复评分按钮的顶部横线        → FAIL ('idle', 'eval-satisfaction', 1, '▔▔▔▔▔ …')
  ```

- 门禁（针对当前工作区代码）：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=<仓库外目录>
  97 passed in 6.18s
  $ .venv/bin/ruff check / ruff format --check（dialog.py、test_evaluation_dialog.py）   → 通过
  $ .venv/bin/python -m ty check --error-on-warning --python-platform <linux|darwin|win32> …   → 三个平台均通过
  $ .venv/bin/python aixcoding/tools/check_import_boundaries.py    → OK
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
      → check OK — 148 registration row(s) / 227 marker(s), 0 warning(s)
  $ .venv/bin/python aixcoding/tools/check_r3_markers.py --base HEAD
      → 仅本地未跟踪的 .trae/ 目录报错（非本批次），本批次文件无违规
  ```

  运行测试前后 `~/.chrys/settings.yaml` 中的主题保持为 `chrys`。
- 局限：开发 AI 只能检查渲染出的文本和布局，实际观感需责任人在本机终端确认。预览导出在
  `/tmp/user-evaluation-dialog-80x24.svg`（未填写）、`/tmp/user-evaluation-dialog-80x24-filled.svg`
  （已填写）、`/tmp/user-evaluation-dialog-narrow.svg`（62 列宽窗口），均为临时文件，不在仓库内。

## 2026-12-09 责任人提出的四项界面调整（选中样式、时间分配输入、间距、提交校验）

- 反馈：① 评分选中时不应出现黑色背景，且数字未居中；② 100% 时间分配控件在 TUI 下不好用，
  改为传统表单输入，但仍要一端填 60% 时另一端自动变成 40%；③ 表单标签与其控件之间需要间距；
  ④ 验证信息不要在打开弹窗时直接显示，应在点击「提交评价」时校验，不通过再显示。
- 根因与修复：
  - 选中样式：Textual 默认给聚焦按钮应用「反显」样式，而选中项的字是深色，反显后数字所在的
    格子变成深色；按钮为 2 行高，数字只占上面一行，所以也不居中。评分按钮改为 1 行高、无边框
    （悬停、聚焦、按下状态都显式去掉边框），聚焦时不反显，选中项为单格紫色底、数字居中。
  - 时间分配：`EngagementBar` 自绘条形控件删除，改为两个 `Input`（`type="integer"`）。
    一端输入有效百分比时另一端自动写入 100 减去该值；清空一端时另一端的值仍然有效；
    超过 100 时不作为有效值，校验时提示「工作时间分配需为 0–100 的整数」。
  - 间距：四个标签下方各留 1 行空行；为保持 80×24 完整显示，评分按钮和时间分配行各压缩为 1 行。
  - 校验时机：「提交评价」按钮不再置灰。点击时才校验，校验不通过则在文本框下方显示问题，
    不发起请求；之后随填写进度更新，填完后清空。
- 期间发现并修复的问题：CSS 中残留了一份旧样式块（评分按钮 2 行高、时间分配条 3 行高），
  覆盖了新规则，曾使弹窗变成 26 行；删除旧块后又补齐了被一并删掉的字数统计样式和标签下边距。
- 测试变化：
  - 删除滑块相关用例，新增 `test_share_inputs_fill_each_other_to_a_hundred`、
    `test_share_over_a_hundred_is_not_a_value`、`test_submit_validates_when_pressed_and_lists_the_problems`。
  - 渲染回归测试增加选中项断言：按钮 1 行高、底色接近主题主色而非深色底、数字不反显且居中。
  - 本批次用例数仍为 97（删 2 个、增 3 个，另有用例改写）。
- 对照与验证：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=<仓库外目录>
  97 passed in 8.99s
  $ .venv/bin/ruff check / ruff format --check（dialog.py、test_evaluation_dialog.py）  → 通过
  $ .venv/bin/python -m ty check --error-on-warning --python-platform <linux|darwin|win32> … → 三个平台均通过
  $ .venv/bin/python aixcoding/tools/check_import_boundaries.py    → OK
  $ .venv/bin/python aixcoding/tools/gen_customizations.py --strict
      → check OK — 148 registration row(s) / 227 marker(s), 0 warning(s)
  ```

- 渲染预览（真实应用、80×24 与 62 列窄窗口）：弹窗 24 行；时间分配行显示
  「执行操作类 60 %  审查判断类 40 %」；字数统计正常；未点击提交时提示行为空，点击后显示。
  截图导出在 `/tmp/user-evaluation-dialog-80x24.svg` 和 `/tmp/user-evaluation-dialog-narrow-problems.svg`
  （临时文件，不在仓库内）。
- **design.md 的正文因此修改，需要责任人本人重新签认（状态、日期、确认意见由责任人填写）。**
- 局限：开发 AI 只能检查渲染文本和控件颜色，实际观感需责任人在本机终端确认；原设计中的
  「编码、执行等」「评审、分析等」说明文案在这版实现中省略，如需要可在后续补回（需要再腾出 2 行）。

## 2026-12-22 hv_engagement 提交值写反（已修复）

- 责任人反馈：执行操作类的提交字段是 `hv_engagement`，当前写反了。
- 根因：弹窗 `_share_changed` 把 `_engagement` 维护为「审查判断类」所占百分比（编辑执行操作类
  时存其补数），提交时 `hv_engagement=self._engagement` 直接带出，于是请求体 `hvEngagement`
  实际承载的是审查判断类的占比。
- 修复：`_engagement` 改为持有「执行操作类」所占百分比（编辑审查判断类时存其补数），提交时
  `hv_engagement` 即执行操作类；字段注释同步更正。requirements.md A10 原写的「提交值为
  『审查判断类』所占百分比」按责任人修订惯例更正为「执行操作类」并注明对应 `hvEngagement`
  字段；design.md 正文未绑定字段含义，无需重签。
- 测试：`test_evaluation_dialog.py` 同步 5 处断言期望值（执行操作类填 60 时 `hv_engagement`
  为 60 而非 40 等），提交用例断言 `EvaluationAnswers(7, 8, 49, …)`。
- 复验（本机）：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=/tmp/pytest-eval-engagement
  98 passed in 6.86s
  $ .venv/bin/ruff check / ruff format --check（dialog.py、test_evaluation_dialog.py）  → 通过
  $ .venv/bin/python -m ty check --error-on-warning --python-platform <darwin|linux|win32> … → 三个平台均通过
  $ .venv/bin/python aixcoding/tools/check_docs.py --closure
  check_docs: OK
  ```

- 说明：`gen_customizations.py --strict` 报出 7 个 `.github/workflows/cd.yml` marker 未登记的
  存量错误（非 cd.yml 的报错为 0），与本次改动无关，另行处理。

## 2026-12-09 提交成功后按钮仍显示「提交中…」（已修复）

- 责任人反馈：截图中「提交成功，感谢您的反馈！」出现时，提交按钮仍显示「提交中…」，看起来像
  提示显示得太早。
- 时序核对：成功提示只在 `_submit_answers` 返回 `SubmitOutcome.SUCCESS` 后写入；请求未返回时
  状态区为空。现有 `test_submitting_blocks_resubmit_and_close` 用阻塞的请求验证了这一点。
  因此提示本身没有提前，问题是成功后按钮标签没有复位，造成了错觉。成功提示到弹窗自动关闭
  之间保持 1.2 秒，这是设计要求。
- 修复：成功分支把提交按钮标签复位为「提交评价」，同时保持按钮和其余控件禁用，直到定时关闭。
- 测试：`test_submitting_blocks_resubmit_and_close` 增加两个断言——请求返回前状态区为空；
  返回成功后按钮标签为「提交评价」且仍禁用。本批次 97 个用例通过；ruff、格式、三平台类型检查
  通过。design.md 正文无需再改，本次不新增签认要求。

## 2026-12-09 CI 发现 Windows 状态读取测试断言平台绑定（已修复）

- PR 167 的 AIxCoding Tests 运行 `48240476791` 中，`Custom tests (windows-latest)` 失败：
  `uv run pytest aixcoding/tests -m "not integration and not gc_calibration"` 得到
  `1 failed, 1489 passed, 57 skipped in 73.31s`。`AIxCoding quality gate` 只是因为
  `TEST_RESULT=failure` 汇总失败，不是独立问题。
- 唯一失败用例：`test_evaluation_state.py::test_unreadable_file_logs_the_degrade`。测试把
  `state_path(tmp_path).mkdir()` 作为「状态文件不可读」的真实 I/O 场景，并断言日志含
  `IsADirectoryError`。POSIX 确实抛 `IsADirectoryError`，Windows 对同一操作抛
  `PermissionError`；业务代码记录的异常类型是正确的，测试断言绑定了具体平台。
- 修复：断言改为接受 `IsADirectoryError` 或 `PermissionError`，仍要求日志含「状态文件无法读取」
  和异常类型名；不 mock 文件读取，不削弱「降级必须可追溯」的校验。
- 复验（本机）：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation/test_evaluation_state.py::test_unreadable_file_logs_the_degrade -q --basetemp=/tmp/pytest-eval-windows-fix
  1 passed in 3.16s
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=/tmp/pytest-eval-final
  97 passed in 13.67s
  $ .venv/bin/ruff check aixcoding/tests/evaluation/test_evaluation_state.py
  All checks passed!
  $ .venv/bin/ruff format --check aixcoding/tests/evaluation/test_evaluation_state.py
  1 file already formatted
  ```

- 局限：Windows 只能在 CI 复验，不能在本机重跑；修复后的断言覆盖了 CI 日志中实际记录的
  `PermissionError`。本次只改测试，不改业务代码、design.md 或 ADR，不新增签认要求。

## 2026-12-09 PR 168 独立评审作者侧问题修复（B2 / F-a / F-b / F-c）

- 基线：PR 168 head `cc47c0cb`。评审 P1–P5、F1–F5 的作者侧修复结论保持不变；本次只处理
  评审中要求作者处理的 B2、F-a、F-b、F-c。B1（design 签认状态）、上游 CI macOS 分片重跑
  和真机步骤 4–5 属责任人事项，未代填、未代跑；I1、A10 口径已由责任人于 2026-12-10
  明确确认，记录于 requirements.md 与 design.md。
- **B2（阈值测试缺口）**：`test_show_needs_every_condition` 原先用
  `MIN_COMPLETED_TURNS - 1` 作「不够条件」，与实现里的 `< MIN_COMPLETED_TURNS` 同增同减，
  阈值改成 4 时 97 个用例仍全绿。已改为硬编码边界 `4`，并新增
  `test_minimum_completed_turns_matches_requirement()` 断言 `MIN_COMPLETED_TURNS == 5`。
  变异检验（临时把常量改为 4）：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation/test_evaluation_rules.py -q --basetemp=/tmp/pytest-eval-mutation-4
  2 failed, 11 passed in 2.08s
    FAILED ...::test_minimum_completed_turns_matches_requirement - assert 4 == 5
    FAILED ...::test_show_needs_every_condition - AssertionError: too few turns
  ```

  常量已恢复为 5；两个失败点分别锚定「需求阈值」和「4 轮不得弹出」。
- **F-a（计数门禁说明）**：`flow.py::note_completed_turn()` 的 docstring 明确写出
  `gated()` 有意不参与轮次计数，pytest/CI/Web-driver 下仍累计；行为不变。
- **F-b / F-c（文档漂移）**：`test-plan.md` 的策略表文件名改为 `test_evaluation_*.py`；
  覆盖矩阵改为真实存在的测试名；A23 补入生成物 `tests/architecture/trajectory_wait_manifest.json`；
  `plan.md` 的状态、提交状态、手工验证范围、用例数口径同步为当前事实。除评审列出的 8 个名字外，
  引用核对还发现并修正了 `test_interrupted_turn_is_not_counted` 的文件归属，以及 mock 的
  `test_accepts_any_token_without_login_state` / `test_rejects_missing_token_with_401`。
- 复验（本机）：

  ```
  $ .venv/bin/python -m pytest aixcoding/tests/evaluation aixcoding/tests/mock/test_evaluation_server.py -q --basetemp=/tmp/pytest-eval-review-fix
  98 passed in 7.00s
  $ .venv/bin/ruff check aixcoding/tests/evaluation/test_evaluation_rules.py aixcoding/tests/evaluation/test_evaluation_state.py src/chrys/app/aixcoding/tui/evaluation/flow.py
  All checks passed!
  $ .venv/bin/ruff format --check aixcoding/tests/evaluation/test_evaluation_rules.py aixcoding/tests/evaluation/test_evaluation_state.py src/chrys/app/aixcoding/tui/evaluation/flow.py
  3 files already formatted
  $ .venv/bin/python aixcoding/tools/check_docs.py --closure
  check_docs: OK
  $ test-plan 测试名引用核对
  36 references checked, 0 missing
  $ git diff --check
  OK
  ```

- 本次只改测试、注释和活文档，不改业务行为、design.md 或 ADR，不新增签认要求。
