# 验证记录：TUI 自动更新流程（auto-update）

> 实施完成后填写；每条验证附命令与结果（R8）。活文档，签认前可补。

## 2026-11-11 实施完成首轮机器验证

- 定制测试（本批次五件）：

  ```
  $ uv run pytest aixcoding/tests/auto_update/ -n0 -q
  57 passed in 5.04s
  ```
  （test_client 14：冻结契约全分支 + tier/base_url 优先级 + auth 主机 drift 钉 + 超时上界；
  test_state 10：缓存往返/降级/原子写/当日判定/计数/标记生命周期；
  test_dialog 6：三选项、强更单选项且 Esc/backdrop 不关、重复 dismiss 恰好一答；
  test_runner 9：per-OS 命令串（等待前缀/失败追加/零删除/镜像根派生）+ 假命令
  端到端（等待-执行-重启序、失败计数且不重启）；test_flow 18：gate 矩阵、D2 双闸、
  三选项状态迁移、缓存重显/到期检查。）

- 全量 aixcoding 定制测试（config 扩展连带）：

  ```
  $ uv run pytest aixcoding/tests/ -n0 -q
  690 passed, 47 skipped in 94.58s
  ```

- 登记对账（预期 110/151/0，design §7）：

  ```
  $ uv run python aixcoding/tools/gen_customizations.py --strict
  gen_customizations: check OK — 110 registration row(s) / 151 marker(s)
  across 18 design(s), 7 retired id(s), 0 warning(s)
  ```

- 静态检查：

  ```
  $ uv run ruff check src/ aixcoding/tests/auto_update/     → All checks passed!
  $ uv run ruff format --check（涉及文件）                    → 全部已格式化
  $ uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys
                                                              → 三平台 All checks passed!
  ```

- Smart Test（--paths=本批次全部变更路径）：

  ```
  $ uv run python scripts/chrys_test.py --smart --paths \
      src/chrys/app/tui/app.py src/chrys/service/aixcoding/config/loader.py \
      src/chrys/service/aixcoding/config/types.py src/chrys/app/aixcoding/update/ \
      src/chrys/service/aixcoding/update/ aixcoding/tests/auto_update/
  tests         23234 passed, 42 skipped, 2 errors (exit 1)
  ```
  2 个 error＝`tests/service/analytics/test_usage_report.py` 两用例 setup 时
  `time.tzset()` AttributeError——**环境性既存失败**（本机 Python 3.14.10 darwin
  构建无 `tzset`，`hasattr` 实测 False；该文件属上游提交 d9201466，本批次零触碰、
  零 import 交集；CI Linux 上该 API 存在）。三分类判定：与本变更无关。

- Architecture 守卫（Smart Test 因上述环境 error 未选跑，本地补跑）：

  ```
  $ uv run pytest tests/architecture -n0 -q -m "not integration and not gc_calibration"
  1249 passed, 1 deselected → 首跑 2 failed（均为本批次合法捕获）：
  ① test_test_hygiene::subprocess-explicit-stdin——spawn_wrapper 两处 Popen 未设
    stdin → 已修（stdin=subprocess.DEVNULL）；
  ② test_trajectory_wait_inventory——check_for_update 3 个等待未分类 → 已按守卫
    命令刷新 manifest（默认 unresolved 规则，逐项复查：15s 总上界网络等待、无
    控制流交接语义，与 catalog 同类同规则）。
  复跑两项守卫 + auto_update 57 用例 + ruff → 全绿。
  ```

## 实施与设计的三处偏差（如实记录，见 self-review.md）

1. **R2 清单缩减**（design 修订六）：对话框文案走 `login.py` 同构的纯字符串常量，
   不经 msg()/i18n 流水线，原 R2 2/3 号（locales pot/po）取消；R2 收敛为仅
   app.py 一处（C158）。**按 R10 须责任人重签 design**。
2. **tier 表落点**：design §2 写"tier 表归 commands.py"，实施中因依赖方向
   （service 档 client 需要它、app 档 commands 只能下行引用）落在
   `service/aixcoding/update/client.py`，`commands.py` 复用其
   `resolve_check_base()` 派生镜像根——单一来源不变，方向更正。
3. **弹框回执通道**：design §3.3 写 `on_confirm` 回调，实施为 `on_result`
   （confirm/later/skip 三态经 `BaseDialog._before_dismiss` 钩子统一投递，
   backdrop/Esc/按钮全部经同一漏斗，恰好一次）。对话框仍不持有 runner 依赖。

## 实施期新增的 lint 事项（R13，待责任人批准）

- `dialog.py`/`flow.py` 文件级 `# ruff: noqa: RUF001`（中文全角标点，对齐
  `app/aixcoding/tui/*` 的 pyproject per-file-ignores 先例——若责任人倾向
  pyproject 条目形态，改法为在 `[tool.ruff.lint.per-file-ignores]` 增加
  `"src/chrys/app/aixcoding/update/*" = ["RUF001"]`，二者取一）。
- `runner.py` 文件级 `# ruff: noqa: RUF001`（修订十新增：失败输出的中文提示
  常量，与上两条同族同处置）。
- `runner.py` 行内 `# noqa: S603` ×2（`spawn_wrapper` 的 Windows/POSIX 两处
  Popen；固定 argv 非 user input，`crypto.py` 同款先例）。
- 测试侧无新增豁免（`aixcoding/tests/**` 既有 `S`/`RUF001` per-file-ignores 覆盖）。
- 合计＝RUF001 文件级 ×3 + S603 行内 ×2，与 self-review.md 的 R13 block 一致。

> 2026-11-12 修订十四结论：本节 5 处散落豁免**已全部删除**，改
> `pyproject.toml` 单条目录级条目（见「修订十四机器验证」）。本节保留为
> 实施期决策留痕，不再是待批事项。

## 首次人工冒烟发现并修复的缺陷（2026-11-11，design 修订八）

责任人本地冒烟（mock server 404 场景）点"立即更新"：TUI 退出后**仍自动重启**，
`update-failures` 未计数——期望失败即停（R-需求④）。根因：POSIX wrapper 用
`curl -fsSL <url> | bash` 管道，退出码取管道末位 bash 的，curl 404 失败后空输入
bash 退出 0，`&&` 误判成功；Windows 同病（`-ErrorAction Stop` 原挂尾部
`Invoke-Expression`，下载 404 为非终止错误穿透）。测试盲区：原 e2e 用
`echo`/`false` 直接当命令，未覆盖"下载失败"路径。

修复（两平台同修）：弃管道，改"mktemp 临时文件 → `curl -o "$tmp"` →
`bash "$tmp"`，检查退出码"；Windows `-ErrorAction Stop` 挂到 `Invoke-RestMethod`
本体。`update_command()` 删除，`commands.py` 只留 `install_script_url()`。
临时文件两分支各自 `rm -f`，D2 语义不变（wrapper 对 flow 状态文件零删除）。

修复后机器验证（2026-11-11）：

```
$ uv run pytest aixcoding/tests/auto_update/ -q    → 59 passed（新增
  test_wrapper_download_failure_tallies_and_stops 下载失败回归；e2e 改用
  file:// 假安装脚本：成功/脚本 exit 1/下载失败三路径）
$ uv run ruff check/format（改动文件）              → 全绿
$ uv run ty check --error-on-warning src/chrys      → darwin 全绿
$ uv run python aixcoding/tools/gen_customizations.py --strict
                                                   → 110/151/0（marker 无增减）
```

责任人复测指引：`rm -f ~/.chrys/aixcoding-update.json` →
`AIXCODING_UPDATE_FORCE=1 AIXCODING_ENVIRONMENT=local … uv run aixcoding-cli` →
点"立即更新" → 预期 TUI 退出、终端可见 `curl: (22) … 404` 与错误提示、**不重启**、
`~/.chrys/update-failures` 增加一行。

## 修订九机器验证（2026-11-11，"下次提醒"语义 + 方向键切换）

```
$ uv run pytest aixcoding/tests/auto_update/ -q    → 61 passed（新增
  test_arrow_keys_switch_button_focus；should-ask/later 测试改写为每次启动
  都弹口径；test_state 增加旧文件 asked_at 忽略用例）
$ uv run ruff check / format（改动文件）            → 全绿
$ uv run ty check --error-on-warning src/chrys      → darwin/linux/win32 全绿
$ uv run python aixcoding/tools/gen_customizations.py --strict
                                                   → 110/151/0（marker 无增减）
```

## 修订十机器验证（2026-11-11，失败输出条件式提示行）

```
$ uv run pytest aixcoding/tests/auto_update/ -q    → 61 passed（形状测试两平台
  均断言提示行存在；e2e 失败路径断言不变）
$ uv run ruff check / format（改动文件）            → 全绿（runner.py 新增
  文件级 RUF001 豁免，R13 待批）
$ uv run ty check --error-on-warning src/chrys      → darwin 全绿
```

## 修订十二机器验证（2026-11-11，弹框键盘问题终审）

根因定位（pty 真实 TUI + 埋点 + SVG 导出 + harness 隔离实验，详见 design
修订十二）：①`AgentLoadDialog` 在更新弹框之后压栈吃键 → 弹框延迟 30s；
②App flat 按钮焦点标记仅 70% 透明度变暗 + DEFAULT_CSS 永远输给
chrys.tcss（实测：同选择器 App 源生效、DEFAULT_CSS 源失效）→ 焦点高亮
改 `DescendantFocus/Blur` 内联样式。责任人 debug 日志实测 Tab 焦点循环
正常（功能从未坏，不可见的是标记）。

```
$ uv run pytest aixcoding/tests/auto_update/ -q    → 65 passed（新增
  test_focused_button_carries_a_visible_inline_highlight、
  test_dialog_delay_is_thirty_seconds、_ask 等待启动模态两个用例）
$ uv run ruff check / format                        → 全绿
$ uv run ty check --error-on-warning src/chrys      → darwin 全绿
  （注：shell 需 VIRTUAL_ENV 正确，否则 ty 误解析到系统 site-packages 报
  chrys.workflows unresolved-import，与本批无关）
```

## 修订十三机器验证（2026-11-11，去除 30s 硬延迟）

两阶段等待（phase 1 grace 5s 等启动模态出现 → phase 2 等栈无模态）。
责任人确认高亮观感终审通过（三按钮静止暗色、聚焦独占主变体实心填充）。
上一节 65 passed 中的 `test_dialog_delay_is_thirty_seconds` 与
`DIALOG_DELAY_SECONDS` monkeypatch 随硬延迟一同删除；`_ask` 等待用例保留
（栈已干净的场景 monkeypatch `STARTUP_MODAL_GRACE_SECONDS = 0.0`）。

```
$ uv run pytest aixcoding/tests/auto_update/ -q    → 64 passed
$ uv run ruff check / format                        → 全绿
$ uv run ty check --error-on-warning src/chrys      → darwin 全绿
```

## 最终态收尾复验（2026-11-11，修订十三后无代码再改）

文档收尾阶段按 R7 复跑一次可复现的独立门禁（未跑全量 Smart Test——那是
责任人批准后的 PR 前动作）：

```
$ uv run pytest aixcoding/tests/auto_update/ -n0 -q
  64 passed in 6.50s
$ uv run ruff check src/chrys/app/aixcoding/update/ \
      src/chrys/service/aixcoding/update/ aixcoding/tests/auto_update/
  All checks passed!
$ uv run ruff format --check（同上三处）
  13 files already formatted
$ uv run ty check --error-on-warning --python-platform darwin src/chrys
  All checks passed!
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 110 registration row(s) / 151 marker(s) across 18 design(s),
             7 retired id(s), 0 warning(s)
$ uv run python aixcoding/tools/check_docs.py
  scanned 24 ADR(s), 40 design(s), 39 self-review(s) → OK
  （默认模式允许本地草案；self-review.md 仍为草案）
$ uv run python aixcoding/tools/check_docs.py --closure
  FAILED with 1 error(s)：
  auto-update/self-review.md: draft decision/review document is forbidden by closure
```

三分类判定：代码与独立门禁全部绿；无新增失败、无新增豁免、无新增上游文件。
`--closure` 的唯一失败＝`self-review.md` 状态仍为草案，属 R10 签认前的**预期**
结果，不是回归——责任人签认后该门即过（design.md 已是「已确认」，六件齐全）。

> 2026-11-12 修订十四注记：本节是修订十三时刻的快照，110/151 已被
> 111/152 取代（C159 登记），"无新增上游文件"亦随之失效——修订十四按
> 责任人批准的 R2 新增了 `pyproject.toml` 一行。现行状态见下节。

## 修订十四机器验证（2026-11-12，R13 集中化）

责任人裁决方案①：批准 R2 新增 `pyproject.toml` 一行。改动＝该文件增单条
`"src/chrys/app/aixcoding/update/*" = ["RUF001", "S603"]`（含 R3 marker
与批准指向），删 `dialog.py` / `flow.py` / `runner.py` 三个文件级
`# ruff: noqa: RUF001` 与 `runner.py` 两处行内 `# noqa: S603`；
`design.md` §4 R2 表新增第 5 行、§7 登记 C159、strict 预期改 111/152/0。
同族先例＝`catalog-auth-gating/design.md:20-25`（不新增文件级 noqa、
就地注释含理由与批准指向）与 `pyproject.toml:237`（installer.py 集中式 S603）。

```
$ uv run ruff check --no-fix src/ tests/ scripts/… aixcoding/tests/auto_update/
  All checks passed!
$ uv run ruff format --check（同范围）
  2761 files already formatted
$ uv run ruff format src/chrys/app/aixcoding/update/runner.py
  1 file reformatted   （删 noqa 后两处 Popen 压成单行，复跑 --check 全绿）
$ uv run ruff check --no-fix --select RUF001,S603 --ignore-noqa \
      --output-format concise src/chrys/app/aixcoding/update/
  All checks passed!   （改动前同命令 9 errors：7 RUF001 + 2 S603）
$ uv run ty check --error-on-warning --python-platform darwin src/chrys
  All checks passed!
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 111 registration row(s) / 152 marker(s) across 18 design(s),
             7 retired id(s), 0 warning(s)   （与 design §7 预期一致）
$ uv run python aixcoding/tools/check_r2_diff.py --base HEAD
  check_r2_diff: OK
$ uv run python aixcoding/tools/check_r3_markers.py --base HEAD
  base=HEAD upstream_changed=3 marker_checked=2 exempt=3 → OK
$ uv run python aixcoding/tools/check_docs.py
  OK   （--closure 仍 1 error：self-review.md 草案，签认前预期）
$ uv run pytest aixcoding/tests/auto_update/ -n0 -q
  1 failed, 63 passed   （00:11 CST，见下）
$ TZ=UTC uv run pytest aixcoding/tests/auto_update/ -n0 -q
  64 passed in 5.86s
$ git diff --check && git diff --stat uv.lock
  OK；uv.lock 未变动
```

三分类判定：`test_state.py::test_is_today_uses_the_local_calendar_day`
在 `2026-11-12 00:11 CST` 失败——断言「一小时前仍是同一天」跨午夜不成立
（`now - 3600` 落到前一日）。`state.py` 与该测试文件本轮**零改动**；
换 `TZ=UTC` 后同一套件 64 passed，判定为**既有跨午夜时钟边界缺陷**，与
R13 集中化无关。是否单开微改动修该断言待责任人裁定，本轮按 R5 未扩大
范围。其余门禁全绿：豁免标记 5→1、登记 110/151 → 111/152、
`--ignore-noqa` 由 9 处归零（配置级豁免生效，非"删 noqa 瞒过"）。

## 修订十五机器验证（2026-11-12，时钟注入）

责任人裁定口径：「本次新加的测试就修，否则不修」。三条证据判定
`test_is_today_uses_the_local_calendar_day` **系本批次新增**：
①`aixcoding/tests/auto_update/test_state.py` 未被 git 跟踪，整个
`auto_update/` 目录为 R4 新增；②该用例名在 git 全史唯一出现于
`0a53ecb4`（2026-11-11「untracked files on main_aixcoding_cli」快照，
19 个新文件 2578 行）；③0.28 final 分支无 `is_today`/state 相关测试，
本节首轮亦记为「test_state 10：…当日判定…」。→ 按条件修。

修复＝把 `now = time.time()` 改为**固定本地当天中午 12:00**
（`datetime.fromtimestamp(time.time(), tz=UTC).astimezone().replace(hour=12, …)`，
与 `state.py` 的 DTZ-clean 写法同构），产品代码零改动、零上游文件；
`import time` 因 `test_skip_today_marker_lifecycle` 仍在用而保留。

```
$ uv run ruff check --no-fix aixcoding/tests/auto_update/test_state.py
  All checks passed!
$ uv run ruff format aixcoding/tests/auto_update/test_state.py
  1 file reformatted   （复跑 check / format --check 均绿）
$ date → 2026-11-12 00:26:37 CST   （仍在原来的失败窗口）
$ uv run pytest aixcoding/tests/auto_update/ -n0 -q
  64 passed in 7.67s
$ TZ=UTC / TZ=America/New_York / TZ=Pacific/Kiritimati（同套件）
  64 passed / 64 passed / 64 passed
$ uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q
  697 passed, 47 skipped in 17.77s
$ uv run ruff check --no-fix src/ tests/ aixcoding/tests/ → All checks passed!
$ uv run ruff format --check（同范围）→ 2810 files already formatted
$ uv run ty check --error-on-warning --python-platform darwin src/chrys
  All checks passed!
$ uv run python aixcoding/tools/gen_customizations.py --strict → 111/152/0 OK
$ uv run python aixcoding/tools/check_docs.py --closure → OK
$ check_r2_diff --base HEAD / check_r3_markers --base HEAD → OK
$ git diff --check → OK
```

## 最终态 Smart Test（2026-11-12，定稿前全量门禁）

按 `DEVELOPMENT.md §4.2` 统一入口 `verify.py --smart`，`--paths` 只列
本批次全部变更路径（8 项，含 `pyproject.toml`、上游 3 文件、定制源码
两目录与测试目录）。**注意：因 `pyproject.toml` 属全局测试配置，Smart Test
按既有规则自动升级为 `--full`**，跑的是完整本地非集成 pytest 范围
（不是 Smart 选样子集）；两套均执行、无短路。

```
$ uv run python aixcoding/tools/verify.py --smart --paths \
    pyproject.toml src/chrys/app/tui/app.py \
    src/chrys/service/aixcoding/config/loader.py \
    src/chrys/service/aixcoding/config/types.py \
    tests/architecture/trajectory_wait_manifest.json \
    src/chrys/app/aixcoding/update/ src/chrys/service/aixcoding/update/ \
    aixcoding/tests/auto_update/
  Smart Test found 8 changed path(s): …（8 项逐一列出）
  Smart Test escalated to --full: global test environment or configuration
                                 changed: pyproject.toml
  Running the complete local non-integration pytest scope …

  custom    passed  exit 0; 697 passed, 47 skipped in 30.26s
  tests     38096 passed, 143 skipped, 2 errors (exit 1)
  architecture  not run: the suite above failed
  Summary: FAILED (exit 1)
  Fork verify Summary: FAILED (exit 1)
```

**2 个 error 的三分类判定：环境性既存失败，与本批无关**：
`tests/service/analytics/test_usage_report.py` 两个用例在 setup
`_utc_plus_eight()` 调 `time.tzset()` → `AttributeError: module 'time'
has no attribute 'tzset'`（本机 Python 3.14.10 darwin，`hasattr` 实测
False；CI Linux 有该 API）。该文件属上游提交 `d9201466`，本批次零改动、
零 import 交集；实施期首轮 Smart Test 亦为同样 2 个 error（见上文）。
与本次修订（R13 集中化、时钟注入）无因果关系。

`architecture` 套件因上游套件 exit 1 被短路未跑，本地按同口径补跑：

```
$ uv run pytest tests/architecture -n0 -q \
      -m "not integration and not gc_calibration"
  1251 passed, 1 deselected in 272.26s
```

**结论**：定制套件全绿、上游完整套件 38096 passed 仅 2 个已知环境性
error、architecture 守卫补跑全绿。除该 2 项外本批改动零回归；CI（Linux）
不受 `tzset` 影响。Smart Test 通过不等于全套件通过，此处实跑的是升级后的
完整范围，口径如实申报。

## 待补（后端就绪后 / 责任人排期）

- 真实环境联调：`/csas/api/v2/releases/check` 上线后，将本机指向真实 tier 复测
  检测-弹框-更新-重启全链路（责任人称当前环境非生产，属预期不可达）。
- Windows 实机冒烟（test-plan 冒烟 8）：wrapper console 输出可见性、
  `Get-Process` 等待、`Invoke-RestMethod -ErrorAction Stop | Invoke-Expression`
  执行与重启。修订八形态＝**POSIX 弃管道改临时文件下载**；Windows 保留
  `Invoke-RestMethod | Invoke-Expression`，但把 `-ErrorAction Stop` 挂到下载
  命令本体，使 404 成为终止错误被 catch 计数（design §3.4「绝不使用管道」
  的措辞比实施态更严格，重签时宜按此口径校正）。Windows 语法为静态构造
  （test_runner 命令串断言），实机行为待验。
- ~~最终态 Smart Test（全量门禁）~~：2026-11-12 已按最终 paths 跑完，
  见下节；**闭环**。PR 待责任人批准执行。
- ~~`test_state.py::test_is_today_uses_the_local_calendar_day` 跨午夜断言~~：
  责任人 2026-11-12 裁定「本次新加则修」，已按修订十五固定当天中午并复验
  任意时区 64 passed（见上节），**闭环**。

## 独立第二 AI 评审处置（2026-11-12，方案 3 最小处置）

评审 AI＝**Deepseek-V4-Pro**（独立第二 AI，与开发 AI 不同源）；开发
AI＝**CodeBuddy / GLM5.3**（标识由责任人提供）。评审读取六件文档与
git diff 后给出 5 项 findings，责任人拍板按方案 3 处置：**零上游改动、
零重签、零提交**，仅动活文档与记录档追加。

| finding | 严重度 | 处置 |
|---|---|---|
| 1 双 AI 评审身份未落盘（头部缺两个字段、无「评审结论」节、「自查主体＝实施 AI」像实现者自查） | blocker | `self-review.md` 补 `评审 AI` / `开发 AI` 字段、更正主体表述、按 SELF-REVIEW-HOWTO §三 新增「2026-11-12 评审结论：通过」节（轮次 / blocker 处置 / 未修项） |
| 2 R1/R2 摘要漏 `trajectory_wait_manifest.json`（实测 3 个上游文件 14 insertions） | suggestion | R1/R2 条目后追加补记，补齐第 3 个文件并说明「须重签」已闭环 |
| 3 「请求」节与头部「已确认」状态矛盾 | suggestion | 「请求」节后追加补记逐项标注闭环，原文保留为历史快照 |
| 4 R13 漏第③类测试豁免（`test_runner.py` 平台 skipif） | suggestion | R13 条目后追加补记补上第 2 类豁免；`plan.md` 的 PR「新增豁免清单」由 1 条改列 2 条 |
| 5 R3/R13 批准注释拆两行、`R13 exemption ledger` 非规范清单名 | nit | **不修**，理由落 `self-review.md` 未修项：门禁已过，压成单行会连带 C159 登记锚、design §4 行数与 `--strict` 复跑；且本轮定位零上游改动 |

复核命令与结果（本轮改动纯文档，零代码 / 零上游文件，故不重跑测试套件）：

```
$ uv run python aixcoding/tools/check_docs.py --closure
  OK   （24 ADR / 42 design / 41 self-review，签认零草案）
$ uv run ruff check --no-fix src/ tests/ aixcoding/tests/
  All checks passed!
$ uv run ruff format --check src/ tests/ aixcoding/tests/
  2812 files already formatted
$ git diff --check
  OK
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check FAILED — 2 error(s), 0 warning(s):
  ERROR skills-aixcoding-dirs/design.md: duplicate id `C158`
         (already used by auto-update/design.md)
  ERROR skills-aixcoding-dirs/design.md: duplicate id `C159`
         (already used by auto-update/design.md)
```

**`--strict` 这两项 error 不是本轮改动引入，且不在本批可控范围，如实申报**：
并行批次 `skills-aixcoding-dirs`（已 tracked，属他人工作树）在
`verification.md:23` 记录「第二轮撞号重编…本批 C147-C160 全段撞号——
整体后移为 **C158-C171**（占号快照 = `main_aixcoding_cli@9d824cb5`
最大 C157）」，其 `design.md:243-244` 已占 C158 / C159-C160；而本批
`design.md:102` 的登记高水位同样是 C157（2026-11-11 `--report` 实测），
故两批**同时从 C158 起编号**而撞号。本批评审处置前 `--strict`
111/152/0 全绿，此次复跑是他人批次落盘后的新状态；本轮对本批
`design.md` / `pyproject.toml` / 他人文件均**零改动**，`check_docs`
扫描数由 40 design / 39 self-review 增至 42 / 41 亦印证并行变更。
撞号须由责任人裁决哪一批后移编号，本轮**未擅自改动任何登记号**。

如实申报：① 修复增量**未再调用评审 AI 复审**，以机器门禁复跑与责任人
抽查为准；② 本轮零上游改动、零重签，C158/C159 登记锚保持原样；
③ 特性分支 `feat/aixcoding-auto-update-v2` 上 24 个文件**已被 stage**
（本轮未执行 `git add`，属并行工作树状态；其中 4 份文档为 `AM`——
index 中是评审处置前的版本，本轮改动仅在未暂存工作区）；
**未 commit / 未 push**。若直接提交，需重新 `git add` 那 4 份文档。

## 责任人裁决：本批后移（2026-11-12，登记号撞号闭环）

责任人裁决原文：「撞号怎么裁决：**本批后移**」＋「授权」。据此把本批
两个登记点整体后移，**未触碰他人批次任何文件**，R2 上游 3 个文件及
其行数零改动。本节为现行状态；上文各历史节中的 C158/C159、
「登记锚保持原样」「待裁决」等陈述均为**当时快照**，按 R10 不改写，
与本节不矛盾。

### 后移目标实测依据

`--report` 在撞号状态下输出不完整，故手工扫描全部 design 的 active /
retired 登记与撤销备案：当前活跃登记最大 **C166**；并行批次
`skills-aixcoding-dirs` 的 C167-C171 已备案撤销且按惯例不复用；本批
原 C158/C159 与该批 C158 / C159-C160 冲突。→ 取 **C172 / C173**
（跳过 C167-C171 号段）。

### 改动清单（本批 6 个文件）

| 落点 | 改动 |
|---|---|
| `design.md` | §4 R2 表、§7 登记表、§12 回滚条目、头部修订（六）/（十四）的 C158/C159 → C172/C173；追加修订（十六）、§0 前置事实 9 补记、§7 表格后补记 |
| `plan.md` | 状态节、实施 C / 修订十四待办、PR 豁免清单的登记号同步；撞号待裁决项改为已闭环；追加后移说明 |
| `self-review.md` | 头部修订（五）、评审结论节补记、未修项登记锚同步；「未验证 / 待裁决事项」保留历史原文并追加闭环补记 |
| `verification.md` | 追加本节 |
| `test-plan.md` | 平台豁免节 R13 ②类登记号同步 |
| `src/chrys/app/aixcoding/update/runner.py:123` | 注释 `registered as C159` → `C173`（纯注释，零行为变更） |

`design.md` 的 §0「登记高水位 C157」、§7 与 §13 的 `--strict`
111/152/0 均**保留为已签认原行**：前者是 2026-11-11 的时刻快照，
后者是「相对本批基线 109/150 各 +2/+2」的内部对账口径；两者各以
追加补记说明，不改写（R10）。同理，`self-review.md` 已签认正文与
本文档各历史验证节里的 111/152/0 保留为历史门禁结果。

### `--strict` 恢复

```
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 116 registration row(s) / 161 marker(s) across 19 design(s),
             7 retired id(s), 0 warning(s)
```

全库绝对值由 111/152 变为 116/161，差值 5 行 / 9 marker **全部来自
并行批次 `skills-aixcoding-dirs` 等他人落盘**，本批自身仍为 +2/+2
（C172 / C173 两行两 marker），`0 warning` 不变。

### 最终门禁复跑（本轮改动后，9 项全绿）

```
$ uv run python aixcoding/tools/check_docs.py --closure
  scanned 24 ADR(s), 42 design(s), 41 self-review(s) → OK
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 116 / 161 / 19 design(s) / 7 retired / 0 warning
$ uv run python aixcoding/tools/check_r2_diff.py --base HEAD
  base=HEAD changed=24 upstream_changed=3 approved_pool=104 → OK
  （其它批次 R2 表历史措辞 warn 若干条，与本批无关、非 error）
$ uv run python aixcoding/tools/check_r3_markers.py --base HEAD
  upstream_changed=3 marker_checked=2 exempt=3 → OK
$ uv run ruff check --no-fix src/ tests/ aixcoding/tests/
  All checks passed!
$ uv run ruff format --check src/ tests/ aixcoding/tests/
  2812 files already formatted
$ uv run pytest aixcoding/tests/auto_update/ -n0 -q
  64 passed in 5.99s
$ git diff --check              → OK
$ git diff --cached --check     → OK
  EXIT CODES: 0 0 0 0 0 0 0 0 0
```

`runner.py` 为纯注释改动，按其归属目录复跑 `aixcoding/tests/auto_update/`
64 passed；**未重跑 Smart Test 全量**（本轮零产品代码逻辑变更，定稿全量
证据见上文「最终态 Smart Test」）。如实申报：Smart Test 通过不等于全
套件通过，此处口径为注释级改动 ＋ 九项独立门禁。

### 签认与 git 状态

- 责任人 2026-11-12 明确裁决「**不重签**」：`design.md` 的 R2 清单
  （3 个上游文件及各自行数）**未变**，按 DEVELOPMENT §4.1 判定不触发
  重签；头部「已确认 / 2026-11-12」保持责任人本人落盘值，AI 未代填，
  本轮亦未改动任何签认字段。
- 本轮按授权以显式路径 `git add` 上述改动；**未 commit / 未 push**。
- 特性分支 `feat/aixcoding-auto-update-v2`；旧分支
  `feat/aixcoding-auto-update` 与提交 `5396dfe1` 保留作备份。

## 弹框严格模态（修订十七，2026-11-12）

责任人裁决「按 B 执行」：两种更新弹框统一严格模态，Esc 与点击外部
均不关闭，按钮为唯一退出路径；同时明确**不支持英文**、不推翻
ADR-0005/0010、不启动 i18n 例外程序。上文各历史节中的「Esc/点击外部
＝下次提醒」「强更框 Esc/backdrop 不可关」「backdrop/Esc/按钮全部经
同一漏斗」等陈述均为修订十七前快照，按 R10 不改写，现行状态以
本节与 design 修订（十七）为准。

### 改动清单

| 落点 | 改动 |
|---|---|
| `src/chrys/app/aixcoding/update/dialog.py` | `dismiss_on_backdrop=False`（原 `not force_upgrade`）；`action_answer_escape()` 改为两种变体共用 noop、保留 `priority=True` binding 吞 Esc 防冒泡；模块 docstring、BINDINGS 注释、`_before_dismiss` 注释同步新不变量 |
| `aixcoding/tests/auto_update/test_dialog.py` | 反转 `test_escape_counts_as_later_on_normal_release` → `test_escape_does_not_close_either_variant`（两种变体按 Esc 后 `answers == []` 且 `app.screen is dialog`）；新增 `test_backdrop_click_does_not_close_either_variant`（`_dismiss_on_backdrop is False` + `pilot.click(offset=(0,0))` 后不产生回答）；强更单选项、按钮回答、重复 dismiss 恰好一答等原用例不变 |
| `design.md` | 追加修订（十七），取代 §3.3 / §9 / §13 的原退出口径，原行不改写 |
| `requirements.md`、`test-plan.md`、`self-review.md`、`plan.md`、`verification.md` | 追加补记，声明现行口径与历史快照边界 |

`test_dialog.py` 用例 7→8；backdrop 点击用例有效性由上游
`tests/app/tui/behaviors/test_click_outside_dismiss.py:150-156`
反证（gate 打开时同一 `pilot.click(offset=(0,0))` 会 dismiss）。

### 不变量与边界

- 普通版本「下次提醒 / 跳过此版本」仍是显式取消路径；「未保存工作
  保护」由弹框文案与按钮承载，不再依赖 Esc/背景点击。
- `_before_dismiss` 的 `None → LATER` 兜底保留为防御；Esc/backdrop
  封死后实际不可达，`flow.py::_ask` 的 `answered` future 只由按钮
  `deliver`，不会产生孤儿回答或挂死。
- 零上游文件、R2 清单（3 个上游文件及行数）未变、零 `locales`/
  pot/po/oracle、零 `pyproject.toml`、零登记号、`--strict` 无波动、
  零新增 R13 豁免；按 DEVELOPMENT §4.1 不触发重签，头部签认字段
  保持责任人 2026-11-12 本人落盘值。

### 机器验证（2026-11-12 最终态，9 项全绿）

```
$ uv run python aixcoding/tools/check_docs.py --closure
  scanned 24 ADR(s), 42 design(s), 41 self-review(s) → OK
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 116 registration row(s) / 161 marker(s) across 19 design(s),
             7 retired id(s), 0 warning(s)
$ uv run python aixcoding/tools/check_r2_diff.py --base HEAD
  check_r2_diff: OK
$ uv run python aixcoding/tools/check_r3_markers.py --base HEAD
  base=HEAD upstream_changed=0 marker_checked=0 exempt=3 → OK
$ uv run ruff check --no-fix src/ tests/ aixcoding/tests/
  All checks passed!
$ uv run ruff format --check src/ tests/ aixcoding/tests/
  2812 files already formatted
$ uv run pytest aixcoding/tests/auto_update/ -n0 -q
  65 passed in 6.11s
$ uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q
  715 passed, 47 skipped in 17.08s
$ git diff --check                 → OK
  EXIT CODES: 0 0 0 0 0 0 0 0 0
$ uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys
  All checks passed! ×3（三平台分别实跑，exit 0）
```

`test_dialog.py` 7→8 用例（`auto_update` 64→65 passed），全量定制
714→715 passed；`--strict` 仍 116/161/0（本轮未新增登记点或 marker）。
`check_r3_markers` 的 `upstream_changed=0` 印证本轮零上游文件改动。

如实申报：**未重跑 Smart Test 全量** —— 本轮改动限于
`src/chrys/app/aixcoding/update/dialog.py` 与 `aixcoding/tests/auto_update/`
两个定制路径，按归属目录复跑 auto_update 与 aixcoding 全量；本批定稿
全量证据仍见上文「最终态 Smart Test」。Windows 分支行为（`pilot.click`
backdrop / Esc noop）由 PR #119 的 Windows CI 复跑确认，本地 darwin
只能验证 POSIX 侧；按 DEVELOPMENT §7，CI 结果证据归 PR checks，不回写
仓库文档。

### 签认与 git 状态

- design 用追加修订记录落法（责任人裁决「追加修订记录」），不重签；
  AI 未代填任何签认字段。
- 本轮**未执行 git 写操作**；提交说明另备，未 commit / 未 push。

## local tier 去 /csas（修订十八，2026-11-12）

责任人裁决「确认只改 mock」＋「local 对应的也去掉」。`catalog.py`
的 local base 是 `http://127.0.0.1:7777`（origin 直出、无 `/csas`），
dev/prod 才带部署前缀；本批 local 原先写成
`http://127.0.0.1:7778/csas`，与既有形态不一致。本次两端配对修正。

### 改动清单（6 个代码/mock 文件、12 处）

| 落点 | 改动 |
|---|---|
| `src/chrys/service/aixcoding/update/client.py` | `_TIER_BASES["local"]` → `http://127.0.0.1:7778`；tier 表注释补「local 从 origin 直出、前缀属真实主机而非冻结路径」 |
| `aixcoding/mock/update/server.py` | `API_PREFIX` `/csas/api/v2` → `/api/v2`（`RELEASE_ROUTE` 与 `:579` 日志由常量派生，自动跟随）；模块 docstring 同步 |
| `aixcoding/mock/update/__init__.py`、`README.md`（2 处）、`aixcoding/mock/__main__.py:90` | 端点路径描述四处同步 |
| `aixcoding/tests/auto_update/test_client.py` | 三处 `_point_at` 去掉 `/csas` 后缀；`test_tier_bases` 的 local 期望改 `http://127.0.0.1:7778` |

`aixcoding/tests/mock/test_update_server.py` 的 6 处 URL 全部由
`update_server.RELEASE_ROUTE` 常量构造，**零改动自动跟随**；
`test_client.py:156` 的 `check_url()` 断言由 `expected` 拼接，同样
自动跟随。

### 明确不动的引用

- **冻结路径段** `api/v2/releases/check` 未变；`/csas` 是 dev/prod
  真实部署主机的前缀，不是 wire 契约的一部分（`design.md §0`
  前置事实 2 的 `GET {base}/api/v2/releases/check` 本就正确）。
- `client.py` dev/prod、`test_client.py` dev/prod/unknown 期望与显式
  `base_url` 覆盖（`http://10.0.0.9/csas`）、`test_runner.py` 三处
  prod 形态 base、`catalog.py` / `auth/environments.py` 的 tier 地址
  全部保留。镜像根取 base 的 **origin**，`/csas` 本就不参与，零影响。
- `requirements.md:28` 冻结契约原文与 `:49` 的 PROD/DEV 502 探测
  记录属真实部署与历史快照，按 R10 不改写，另以补记说明分界。
- 按 R6 未触碰他人批次与考古快照：
  `aixcoding/docs/batches/mock/verification.md:40`、
  `batches/mock/design.md:100`、
  `batches/devtools/archaeology-report-0.28.0.md`（4 处）；
  另约 20 处只提端口 `7778` 不带路径的引用不受影响。
- 零上游文件、R2 清单（3 个上游文件及行数）未变、零登记号、
  `--strict` 无波动、零新增 R13 豁免；按 DEVELOPMENT §4.1 不触发
  重签，AI 未代填任何签认字段。

### 机器验证（2026-11-12 最终态，10 项全绿）

```
$ uv run python aixcoding/tools/check_docs.py --closure
  scanned 24 ADR(s), 42 design(s), 41 self-review(s) → OK
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 116 registration row(s) / 161 marker(s) across 19 design(s),
             7 retired id(s), 0 warning(s)
$ uv run python aixcoding/tools/check_r2_diff.py --base HEAD        → OK
$ uv run python aixcoding/tools/check_r3_markers.py --base HEAD
  base=HEAD upstream_changed=0 marker_checked=0 exempt=3 → OK
$ uv run ruff check --no-fix src/ tests/ aixcoding/tests/ aixcoding/mock/
  All checks passed!
$ uv run ruff format --check src/ tests/ aixcoding/tests/ aixcoding/mock/
  2827 files already formatted
$ uv run pytest aixcoding/tests/auto_update/ aixcoding/tests/mock/ -n0 -q
  152 passed, 2 skipped in 21.84s
$ uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q
  715 passed, 47 skipped in 20.51s
$ uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys
  All checks passed! ×3
$ git diff --check                 → OK
  EXIT CODES: 0 0 0 0 0 0 0 0 0 0
```

`check_r3_markers` 的 `upstream_changed=0` 再次印证零上游文件改动。
本地 mock 端点变更由 `aixcoding/tests/mock/` 全套（含 launcher 组合
服务）覆盖，均通过。

如实申报：**未重跑 Smart Test 全量** —— 本轮改动限于定制目录的
local tier 地址与本地 mock 路由，按归属目录复跑 auto_update / mock
两套与 aixcoding 全量；本批定稿全量证据仍见上文「最终态 Smart
Test」。真实 prod/dev 端点未改，无需内网联调复验。

### 签认与 git 状态

- design 用追加修订（十八）落法、不重签（§4.1，R2 清单未变）；
  五件活文档以补记同步，历史快照原行不改写。
- 本轮**未执行 git 写操作**；提交说明另备，未 commit / 未 push。

## Peer Review 推荐方案 A 修复（design 修订十九，2026-11-12）

### 依据与处置

责任人粘贴 Peer Review 裁决报告并授权「按推荐帮我修改吧」。评审基线
`d764f4d5..951f8884`（4 提交、28 文件 +3975/-8）；本机只读复核确认
finding-A/B/C/D 与 design 已签认正文的措辞差均成立。按推荐方案 A：

- **finding-A**（修）：`aixcoding/tests/auto_update/test_runner.py` 三处
  `skipif(WIN32)` 的 reason 原称「Windows twin runs on Windows CI」，实际
  Windows CI 只有 `test_windows_wrapper_shape` 命令串断言、POSIX 三条
  `file://` e2e 并无同构孪生；改为如实口径（真实 console e2e 属冒烟 8）。
- **finding-C**（修）：`src/chrys/app/aixcoding/update/commands.py`
  `mirror_root()` docstring 删去「flow 判定更新命令不可用」的不实说法，
  改述 base 不可解析时得到相对 `/install.sh|/install.ps1`、由 wrapper
  下载失败分支计数并停止兜底。
- **finding-B**（锚定）：`src/chrys/app/aixcoding/update/runner.py`
  `build_windows_wrapper()` docstring 显式写明镜像安装脚本必须 `throw`
  失败——`exit 1` 在 `Invoke-Expression` 内会终止 powershell 进程、绕过
  catch，导致失败计数与停止提示同时丢失。核对
  `aixcoding/release/install-internal-mirror.ps1`：13 处 `throw`、
  零处裸 `exit 1`，现行脚本符合约定。命令串零改动。
- **finding-D**（留记录、驳回修复必要性）：POSIX `tmp=$(mktemp) || exit 1`
  不追加失败计数，按评审建议不改代码；理由写入 design 修订（十九）。
- **design 修订（十九）**：覆盖六处历史快照措辞差（§3.3 文案走 i18n、
  §3.3 `on_confirm` 签名与答案交付、§3.3/§9/§13 Esc 与 backdrop 口径、
  §2/§3.6 tier 表落点、§12 locales 回滚条目、§3.4 两平台「绝不使用
  管道」与 Windows `IRM | IEX` 实际形态），并声明 §12 现行 R2 三文件
  （`app/tui/app.py` +4/C172、`trajectory_wait_manifest.json` 生成产物、
  `pyproject.toml` +3/C173）与 R13 就地注释状态；原行按 R10 不改写。

### 改动清单（8 个文件，本文件在内）

代码/测试 3 个（`test_runner.py` 三处 reason、`commands.py` docstring、
`runner.py` docstring），design 1 个（修订十九），活文档补记 4 个
（`test-plan.md`、`self-review.md`、`plan.md`、本文件）。`check_r2_diff`
运行时本文件尚未补记，故报 `changed=7`。零上游文件、零登记号、
零新增 R13 豁免、零 i18n/pot/po。

### 机器验证（2026-11-12 最终态，12 项全绿）

```
$ uv run python aixcoding/tools/check_docs.py --closure
  scanned 24 ADR(s), 42 design(s), 41 self-review(s) → OK
$ uv run python aixcoding/tools/gen_customizations.py --strict
  check OK — 116 / 161 / 19 design(s) / 7 retired / 0 warning(s)
$ uv run python aixcoding/tools/check_r2_diff.py --base HEAD
  base=HEAD changed=7 upstream_changed=0 approved_pool=104 → OK
$ uv run python aixcoding/tools/check_r3_markers.py --base HEAD
  base=HEAD upstream_changed=0 marker_checked=0 exempt=3 → OK
$ uv run ruff check --no-fix src/ tests/ aixcoding/tests/ aixcoding/mock/
  All checks passed!
$ uv run ruff format --check src/ tests/ aixcoding/tests/ aixcoding/mock/
  2827 files already formatted
$ uv run pytest aixcoding/tests/auto_update/ aixcoding/tests/mock/ -n0 -q
  152 passed, 2 skipped in 27.44s
$ uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q
  715 passed, 47 skipped in 21.26s
$ uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys
  All checks passed! ×3
$ git diff --check                 → OK
  EXIT CODES: 0 ×12
```

`check_r3_markers` 的 `upstream_changed=0` 与 `check_r2_diff` 的
`upstream_changed=0` 再次印证零上游改动；`--strict` 计数与修订十八后
一致，登记号 C172/C173 未动。本文件补记完成后复跑：
`check_docs --closure` OK、`--strict` OK、
`check_r2_diff base=HEAD changed=8 upstream_changed=0` OK、
`check_r3_markers` OK、`git diff --check` OK（12 项门禁结论不变）。

如实申报：**未重跑 Smart Test 全量**——本轮只改 docstring、测试
`skipif` reason 与批次活文档，按归属目录复跑 auto_update / mock 两套与
aixcoding 全量；定稿全量证据仍见上文「最终态 Smart Test」。Windows 实机
冒烟 8、真实内网联调、普通版本 Esc/backdrop 不关的实机复核仍未做；
PR CI 结论以网页 checks 为准。评审 HOWTO ②「换 AI 交叉」为 Q1 建议非
强制，同源 AI 评审独立性弱，是否补异源交叉由责任人裁决，方案 A 不补。

### 签认与 git 状态

- design 以追加修订（十九）落法、不重签（§4.1，R2 清单 3 个上游文件
  及各自行数未变）；四件活文档以补记同步，已签认原行不改写。
- 本轮**未执行 git 写操作**；提交说明另备，未 commit / 未 push。

### 2026-11-19 内网实测修复轮（revision 20）

范围：分支 `fix/auto-update-restart`（基线 31c9cfdc，PR #137）——c0d12395
（离线包重启失败：镜像根钉死生产 origin + 裸命令名重启）、2aa88439（重启改
新终端窗口启动），及两轮评审处置：高 1-4（死代码、修订编号对齐、分支/
落盘、Linux 显示环境判定）、5-7（osascript 后台化、Windows 失败清单路径
转义、argv0 回退移除→安装器目录探测 + None 降级）、F6（Windows 重启移出
try，重启失败不计失败 tally，与 POSIX 对齐）、F8（osascript 参数
shlex.quote 传递）、8-9（branding 插值、测试缺口与过时注释）。
`manual-testing.md` 为本轮内网联调手册，随本节首入库，作为 §10 手动冒烟
的入口文档。

命令与结果（R8）：

- `uv run ruff check` / `ruff format --check`（commands.py、runner.py、
  test_runner.py 三文件）→ All checks passed! / 3 files left unchanged
- `uv run pytest aixcoding/tests/auto_update/ -n0 -m "not integration and
  not gc_calibration"` → **72 passed**（其中 test_runner.py 19 passed，含
  新增：显示环境判定、无 launcher 的 None 降级、ps_quote 引号转义、
  sh -n 语法回归 linux/darwin 双参、POSIX e2e 三件）
- `uv run python aixcoding/tools/gen_customizations.py --strict` → check OK
  — 106/154/20/24/0 warning
- `check_docs.py --closure` → OK；`check_r2_diff --base HEAD` → OK，
  upstream_changed=0（零上游接触面）
- 生成脚本语法另经 sh -n 固化用例覆盖（linux/darwin 双 snippet × wrapper
  全文；`&;` 嵌套回归即由该用例拦截）

遗留与未做：

- 上游套件 `tests/app/tui/widgets/test_chat_panel_scroll.py::
  test_a_new_message_stops_a_scroll_animation_under_way` 在 CI 上为墙钟
  竞态 flaky（1.0s 动画在慢 runner 上提前播完，走底部锚定分支），与本批
  无关；根治建议（duration 加长）属上游 R2——**责任人 2026-11-19 裁决
  本分支不动上游**，根治另行向上游流程提报。
- `test_cd_release_versions.py` × 4 红属 cd 重写工作线，非本批。
- 未做：Windows 实机冒烟（§10 第 8 项）、真实内网新窗口联调（待发版到
  测试机复验）；CI 结论以网页 checks 为准。

### 2026-12-03 修订二十一实施（更新流程整体改造）

范围：工作树（未 commit）——修订二十一全量实施。代码：
`service/aixcoding/update/client.py`（+`AppUpdate.sha256`，解析
`artifact.sha256`）、`service/aixcoding/update/state.py`
（`CHECK_INTERVAL_SECONDS` 退役、docstring 同步）、
`app/aixcoding/update/flow.py`（重写：每次启动检查 + 下载编排
`<config_dir>/updates/<version>/` + sha256 校验 + 同版本包复用 +
`_ask_confirm/_ask_ready` 接缝）、`app/aixcoding/update/dialog.py`
（`UpdateReadyDialog`，确认即装单按钮，复用强更严格模态/Esc 吞掉/
内联焦点高亮）、`app/aixcoding/update/runner.py`（重写：本地包
安装 wrapper——tar.gz/zip 解压 → 包内 `aixcoding-cli install`，
manifest 带摘要时 wrapper 复验；`AIXCODING_UPDATE_FAKE_INSTALL=1`
逃生门写 `update-fake-install-ok`）、`app/aixcoding/update/__init__.py`
（docstring）、**删除 `app/aixcoding/update/commands.py`**；
`aixcoding/mock/update/server.py`（假包路由 `/mock-attachments/<name>`
确定性 tar.gz/zip + `artifact_sha256` 运行时旋钮 + manifest 按 platform
派生 URL 并携带真摘要）；测试五件重写/扩充（见 test-plan.md 补记）；
批次六文档补记。

命令与结果（R8）：

- `uv run ruff check src/chrys/app/aixcoding/update/
  src/chrys/service/aixcoding/update/ aixcoding/tests/auto_update/
  aixcoding/mock/update/server.py` → All checks passed!；
  `ruff format --check` 同集合 → 13 files already formatted
- `uv run pytest aixcoding/tests/auto_update/ -q` → **86 passed**
  （client +4：sha256 三分支与按平台 URL；flow 重写：每次启动检查/
  下载/复用/失败不计 D2/校验失败/就绪弹窗接线；dialog +2：就绪弹窗；
  runner 重写：本地包构造形态 + e2e 五路径含 FAKE_INSTALL）
- `uv run python aixcoding/tools/gen_customizations.py --strict` → check OK
  — 130 registration row(s) / 205 marker(s) across 22 design(s),
  24 retired id(s), 0 warning(s)
- `uv run python aixcoding/tools/check_docs.py --closure` → OK
- `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` → OK
  （upstream_changed=0：app.py/pyproject.toml/等待清单零改动）
- `uv run pytest tests/architecture -k trajectory_wait -q` → 60 passed
  （等待清单零漂移，无需刷新）
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32}
  src/chrys` → All checks passed! ×3
- 残留引用 grep：`update.commands`/`CHECK_INTERVAL_SECONDS` 仅剩上游
  `app/update_check.py` 自身常量（D1 并存，不动）与过期 pycache

本地全链路模拟（责任人要求「看看整个过程是否可以本地调试环境下模拟出来」，
实跑通过）：`/tmp/aixcoding_update_demo.py`（PYTHONPATH=repo root）——
mock 起服 → `check_for_update`（manifest 含 `artifact.url` 与假包真
sha256）→ httpx 下载假包（245 bytes tar.gz，含 `aixcoding-cli` 桩）→
sha256 校验通过 → `build_posix_wrapper` 真实路径（无逃生门）：等父进程
退出 → 解包 → `./aixcoding-cli install`（桩回显）→ 重启标记生成、
tally 零追加 → `FAKE_INSTALL=1`：安装跳过、标记文件含版本号、重启照常。
全链路「检查 → 下载 → 校验 → 本地包安装 → 重启」在本地可完整复演。

遗留与未做（继承上节）：

- Windows 实机冒烟（§10 第 8 项；wrapper Windows 分支本轮仅命令串断言）；
- 真实内网联调待后端发布 `artifact.url` 直链形态后复验（后端契约确认点：
  manifest `artifact.sha256` 是否下发、URL 是否直链安装包）；
- Smart Test 全量未重跑（本轮改动集中于 update 域 + 测试五件，归属套件
  已全量跑过；定稿全量证据见上文「最终态 Smart Test」）；
- git 写操作未执行（按规逐条授权）。

### 2026-12-04 修订二十二处置（Windows「驱动器不存在」）

范围：责任人提交现场问题记录（2026-12-03 整理，未入库）并裁决「可以」按
§7 建议修复。AI 先行核查（对照修订二十一现行 `runner.py`）：D1-D4 仍
成立、D5 已消除、§2 判定链整体消失（详见 plan.md 待办与 self-review
补记）；随后实施：

- `runner.py`：① catch 内 tally 行与 fake-install marker 行改
  `Add-Content -LiteralPath … -ErrorAction SilentlyContinue` 并包
  `try { } catch { }`，POSIX fail 行追加 `2>/dev/null || true`（记账绝不
  掩盖安装失败）；② `Expand-Archive`/`Get-FileHash`/包内 `Test-Path`
  改 `-LiteralPath`；③ Windows fallback 目录改 `%LOCALAPPDATA%\chrys\bin`
  （候选 `aixcoding-cli.exe`/`chrys.exe`；`\usr\local\bin` 死条目消失）；
  ④ `_windows_relaunch_snippet` 先探测再启动——绝对路径走
  `[IO.File]::Exists()`（失效盘返回 False 而非抛 DriveNotFound）、裸命令
  名走 `Get-Command -ErrorAction SilentlyContinue`，失败打
  `_MANUAL_RELAUNCH_HINT`；⑤ `relaunch_argv()` Windows 上安装目录优先于
  PATH（残留映射盘条目不再胜出），POSIX 顺序不变。
- `test_runner.py`：+4 新用例（bare-name 校验、dotnet 校验、fallback
  目录两形态、Windows 安装目录优先），shape 断言按 ①② 更新。

命令与结果（R8）：

- `uv run ruff check` / `ruff format`（runner.py、test_runner.py）→
  All checks passed! / formatted
- `uv run pytest aixcoding/tests/auto_update/ -q` → **90 passed**（+4）
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32}
  src/chrys` → All checks passed! ×3
- `gen_customizations.py --strict` → 130/205/22 design(s)/24 retired/0
  （计数与修订二十一后一致）；`check_docs.py --closure` → OK；
  `check_r2_diff.py --base HEAD` → OK（upstream_changed=0）

遗留与未做：

- Windows 实机按问题记录 §8 复现验收（把 `%LOCALAPPDATA%`/PATH 临时指向
  失效盘符触发更新，确认只报安装原因/人话提示，不再出现
  `DriveNotFoundException`）——并入既有「Windows 实机冒烟」待办；
- 原始根因（§6 现场信息）因旧版被替换无法按原样采集，以 §8 验收为准。

### 2026-12-04 评审意见处置（P1-P6）

范围：责任人提交评审报告（2026-12-04，`feat/auto-update-v2` 未提交改动），
按建议逐条处置（design 修订二十三）：

- **P1**：`aixcoding/tests/mock/test_update_server.py` 两处集合断言纳入
  `sha256` 并断言等于 `fake_package_digest()`；补 `test_external_download_url_carries_no_sha256`
  （空摘要分支）与 `test_artifact_sha256_knob_overrides_the_manifest_digest`。
- **P2**：`client.py::_parse_response` 对 `version` 复用 `_is_strict_semver`、
  新增 `_is_http_url` 限定 `artifact.url` scheme；`test_client.py` 的
  `test_silent_branches_return_none` 参数化新增 `absolute-path-version`、
  `traversal-version`、`non-http-artifact-url` 三条。
- **P4**：POSIX fake 分支 `mkdir -p "$(dirname …)"`，shape 断言补引号形态。
- **P5**：两平台摘要复验挪到解包前；shape 断言补 `index(校验) < index(解包)`。
- **P6**：~~改括号写法~~——实测本项目钉住的 ruff format（target
  `py314`）会把 `except (A, B):` 反向归一化为 PEP 758 风格
  `except A, B:`，括注改动无法保持（`ruff format --check` 全绿证明现形态
  即项目规范格式）。结论：该风格是工具链既有选择，不属本批缺陷，维持
  现状并在此留痕；如需强制括号风格，需单独裁决是否调整 formatter 配置
  （超出本批范围）。
- **P3**：风险留痕（后端 `artifact.sha256` 是否下发），**待责任人裁决**，
  客户端维持现状。

命令与结果（R8）——**门禁清单自此包含 `aixcoding/tests/mock`**（P1 漏网
的直接原因即旧清单未覆盖该目录）：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock -q` →
  **182 passed, 2 skipped**（auto_update 93 / mock 89）
- `uv run pytest tests/app/aixcoding -q` → 目录不存在（评审命令中的该路径
  为惯用写法，本批无此目录）
- `uv run ruff check` / `ruff format --check`（update 两目录 + tests 两目录 +
  mock server）→ All checks passed! / 18 files already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32}
  src/chrys` → All checks passed! ×3
- `gen_customizations.py --strict` → 130/205/22 design(s)/24 retired/0
- `check_docs.py --closure` → OK；`check_r2_diff.py --base HEAD` → OK
  （upstream_changed=0）

遗留：

- **P3 已裁决**（2026-12-04，见下节）：后端不下发摘要 → 支持整体退役；
- Windows 实机复现验收（修订二十二遗留）不变。

### 2026-12-04 修订二十四：`artifact.sha256` 支持退役

范围：责任人裁决「真实接口没看到返回，去掉」。改动——
`client.py`（`AppUpdate.sha256` 与解析删除；P2 的 version/url 严格校验
保留）、`flow.py`（校验分支、`_sha256_matches`、`_drop_package`、
校验失败文案删除；复用判定退化为版本匹配 + 文件存在；meta 不记摘要）、
`runner.py`（`expected_sha256` 参数与两平台复验块删除；其余保持）、
`mock/update/server.py`（manifest 不再带 `artifact.sha256`、
`artifact_sha256` 旋钮与 `fake_package_digest()` 删除；假包路由保留）、
四处测试同步（删摘要用例、改「无摘要步骤」断言）。

命令与结果（R8）：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock -q` →
  **174 passed, 2 skipped**
- `uv run ruff check` / `ruff format --check`（update 两目录 + tests 两目录 +
  mock server）→ All checks passed! / 18 files left unchanged
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32}
  src/chrys` → All checks passed! ×3
- `gen_customizations.py --strict` → 130/205/22/24/0；`check_docs.py
  --closure` → OK；`check_r2_diff.py --base HEAD` → OK（upstream_changed=0）
- 残留 grep：代码内 `sha256` 仅剩 client 注释一句（说明字段不在契约内）与
  无关的 `catalog.py` 指纹
- 本地全链路演示（`/tmp/aixcoding_update_demo.py`，PYTHONPATH=repo root）
  实跑通过：检查（manifest 无摘要）→ 下载假包 → wrapper 本地包安装
  （`install` 桩执行、重启标记生成、零 tally）→ FAKE_INSTALL 分支跳过安装
  并写标记

**残余风险（责任人明示接受，登记于 design 修订二十四）**：更新包无内容
完整性校验、检查与下载均为明文 HTTP。

### 2026-12-04 第二轮评审 N1/N2 处置

范围：第二轮评审（2026-12-04 13:32）确认 P1-P6 全部闭环、可直接提交；
新发现 N1（缓存回退确认后零反馈）、N2（`package.json` 文件名碰撞），本次
顺手关闭（design 修订二十五）：

- `flow.py`：`_confirm_update` 的「无 URL 且无已下载包」分支新增
  `_NO_PACKAGE_NOTICE` 通知（不再静默）；`_safe_url_basename` 保留名单
  加入 `_PACKAGE_META_NAME`。
- `test_flow.py`：+2 用例（缓存回退确认后的通知链路；保留名单单元断言）。

命令与结果（R8）：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock -q` →
  **176 passed, 2 skipped**（+2）
- `uv run ruff check` / `ruff format`（flow.py、test_flow.py）→
  All checks passed! / unchanged
- `generate/check_docs/check_r2_diff` 按既有清单复跑 → 全过（见下条终验）

评审提及的 `ty` 单条诊断（`demo-workflow.py` 的 `chrys.workflows` 导入）
经复核为评审沙箱环境解析问题，不在本批文件内；本机三平台 `ty` 仍全绿。

### 2026-12-07 修订三十二处置（去失败闸、统一跳过判定、可见日志）

> 标题原写作「修订三十二/三十三处置」，是把同期一处**已撤回的临时方案**误记成了
> 修订三十三；修订三十三是随后的原生安装器改造（见本节之后的「修订三十三处置」），
> 与失败闸/跳过判定无关。此处按实际内容更正标题。

**范围**：`aixcoding-update.json` 成为唯一状态文件；D2（`update-failures` /
`update-skip-today` / 阈值门）整体退役，wrapper 不再写任何计数；每次启动必发一次
真实检查；新鲜应答与缓存回退共用同一条显示判定（`latest` 非空、≠ 运行版本、
≠ `skipped_version`）——顺带修掉"新鲜 200 应答不比对 `skipped_version`，同一版本
每次启动重复弹框"的缺陷；每次检查在 `aixcoding.update` 主通道写两条 INFO
（请求 URL / 结果与候选），headers 与响应 body 仍只在 detail 卷。
**SOURCE 门按责任人裁决保持不变**：源码 checkout 必须 `AIXCODING_UPDATE_FORCE=1`
才自动检查/升级。
> 2026-12-07 更正（编号口径）：本节末段原写「修订三十三被撤回，未落代码」，
> 指的是**同期提出过、后被撤回的"放开/去掉 SOURCE 门"临时方案**（该方案未获
> 修订号、未落任何代码）；**修订三十三是随后的原生安装器改造，已实现并落地**
> （见下节「修订三十三处置」），与 SOURCE 门无关。两事不要混读。

**命令与结果（R8）**：

- `uv run ruff check src/ aixcoding/` → All checks passed!
- `uv run ruff format --check src/ aixcoding/` → 1657 files already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台均 All checks passed!
- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/logging_coverage -n0 -q`
  → **118 passed**
- 顺手修掉 logging_coverage 一条陈旧用例：`start_update_and_exit` 自修订二十一
  起要求 keyword-only 的 `package_path`，该用例一直红，现补传 `package_path`/`version`。
- `uv run python aixcoding/tools/verify.py --smart --paths <本批 10 个文件>`
  → 上游 **13794 passed, 9 skipped, 1 failed**；fork **1135 passed, 47 skipped, 6 failed**。
  两条失败均为环境项、与本批无关：
  - `tests/app/tui/screens/main/test_diff_preview_counting.py::test_exit_does_not_join_a_running_count`
    —— 8 并行下子进程探针超 15s 预算；单跑（`-n0`）13.6s 通过；
  - `aixcoding/tests/telemetry/test_binary_cd.py` 6 个参数化用例 —— 需要 GNU
    `sha256sum`，本机未安装（`which sha256sum` 为空，报
    `bash: sha256sum: command not found`）。

### 2026-12-07 评审意见处置（1 边界裁决 + 4 文档准确性）

**边界 1｜`forceUpgrade` 与 `skipped_version` 的优先级**：责任人 2026-12-07 更正
裁决为 **force 优先**（取代同日先前"skip 优先"的临时口径）——同一版本先被跳过、
后被服务端标 `forceUpgrade` 时，强更框照旧弹出（仅"立即更新"、不可取消），
`skipped_version` 保留但不生效；强更框没有"跳过"按钮，不会自我重新武装；运行版本
等于候选版本（服务端脏数据）时仍不弹。实现：`_should_ask` 在 `latest` 判定后加
`if state.force_upgrade: return True`。锁定用例：`test_force_upgrade_overrides_a_skip`
（流程级，断言强更变体再次弹出且 skip 记录保留）与 `test_should_ask_rules`
（规则级，含"force + skipped → True"与"force + 等于运行版本 → False"）。
文档同步：design 修订三十二 ③、requirements Q5 补裁、manual-testing §4。

**文档准确性 2/3/4/5**：

- `manual-testing.md` §4 状态规则：改为"`latest` 非空、且 ≠ 运行版本、且
  ≠ `skipped_version` 时才弹框"（原句逻辑写反）。
- `design.md` 修订三十二 ②：`[diagnostics.logging] panel = true` →
  `[logging] panel = true`（真实解析见 `diagnostics/config.py`，与本批
  `manual-testing.md` §6 口径一致）。
- `manual-testing.md` §2 标题"四道门"→"五道门"（列表实为 5 条）。
- `design.md` 修订三十二 ②：收紧为"请求行每次必有；结果行只覆盖 200/204/304，
  失败分支为请求行 + WARNING、无结果行"，与 `client.py` 实现一致。

**命令与结果（R8）**：

- `uv run ruff check src/ aixcoding/` → All checks passed!
- `uv run ruff format --check src/ aixcoding/` → 1657 files already formatted
- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/logging_coverage -n0 -q`
  → **119 passed**（+1：`test_force_upgrade_overrides_a_skip`）
- `uv run python aixcoding/tools/verify.py --custom-full`
  → **1136 passed, 47 skipped, 6 failed**；6 条失败仍全部是
  `aixcoding/tests/telemetry/test_binary_cd.py` 需要 GNU `sha256sum`
  （本机未安装，`bash: sha256sum: command not found`）的环境项，与本批无关。

### 2026-12-07 修订三十三处置（更新包改为原生安装程序）

**范围**：真实制品改为平台原生安装包（`.exe`/`.pkg`/`.deb`），包内不再有
`aixcoding-cli` 入口与 `install` 子命令；OS 安装器自身要求安装时无运行中实例。
wrapper 由"解压 → 包内 install → 新窗口重启"改为"等父进程退出 → **模拟双击**
启动安装程序"，`relaunch_argv`/`install_log_path`/`-s` 会话恢复/失败 tally
全部删除；`clientType` 改 `cli_v2` 并加 artifact 平台/架构不符拦截；就绪弹框
文案改为"启动安装程序，向导可能提示管理员权限或未知发布者，安装完成后重新
打开 AIxCoding"。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update -n0 -q` → **85 passed**
  （`test_runner.py` 按新契约整体重写；旧文件对 `install_log_path`/
  `relaunch_argv` 的引用已无法导入）
- `uv run pytest aixcoding/tests/mock -n0 -q` → **87 passed, 2 skipped**
- `uv run ruff check` / `uv run ruff format --check`（本批改动面）→ 全绿
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台全绿
- `uv run python scripts/chrys_test.py --smart --paths <本批 9 个文件>` →
  **tests 13795 passed / 9 skipped、architecture 325 passed**（PASSED）

### 2026-12-07 修订三十四处置（所有平台统一 zip，客户端解压后启动）

**范围**：后端 200 应答的 `artifact.url` 在所有平台都返回 zip（示例
`release-installers-linux-aarch64-v0.35.4.zip`），平台安装程序在包内。客户端
新增：`_package_problem`（只收 `.zip`、≥1024 字节、`PK\x03\x04`、包内至少含一个
`.exe`/`.msi`/`.pkg`/`.deb`/`.rpm` 成员，显式排除 `aixcoding-cli.exe`）、
`_unpack_installer`（下载线程内解压到 `unpacked/`，拒绝 `..`/盘符/symlink 成员，
返回最浅安装程序）、复用再校验（每次启动重跑校验并核对 `installer`，失败删
zip + `package.json` + `unpacked/` 后重新下载）。`package.json` 新增 `installer`
字段（`as_posix()` 相对路径）。wrapper 不变：仍是等待 → 模拟双击。

**评审处置（两轮）**：必修 1＝`logging_coverage` 用例按新签名调用
`start_update_and_exit(config_dir, exit_app, *, package_path=…, version=…)`；
必修 2＝缓存复用绕过校验（上段已堵）；第三轮必修＝mock 默认假包用
`ZIP_DEFLATED` 把 4 KiB 零字节压成 219 字节、被 1024 字节下限拒收 —— 改
`ZIP_STORED`，并新增跨模块断言（`server._fake_release_zip` 的字节直接喂
`_package_problem` 为 `None`、`_unpack_installer` 解出 `.deb`）。低优先项：
`_safe_url_basename` 注释措辞、Windows fake-install 补 `CreateDirectory`、
元数据 `installer` 改用规范化成员拼接、design.md 重复句删除。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock aixcoding/tests/logging_coverage -n0 -q`
  → **208 passed, 2 skipped**（auto_update 92；mock + logging_coverage 116）
- `uv run ruff check` / `uv run ruff format --check`（21 个文件）→ All checks
  passed! / already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台 All checks passed!
- `uv run python aixcoding/tools/check_docs.py` → OK
- `uv run python scripts/chrys_test.py --smart --paths <本批 11 个文件>` →
  **tests 13795 passed / 9 skipped、architecture 325 passed**（PASSED）
- 残余风险不变：明文 HTTP + 无内容摘要校验（责任人明示接受，修订二十四）；
  真实性依赖平台签名（Authenticode / Developer ID / dpkg）。未知
  `artifact.platform`/`architecture` 值仍放行（记录于 design 修订三十四⑪）。

### 2026-12-09 PR #166 评审处置（design 修订三十五）

**改动面**：`client.py`（`CheckOutcome` / `CheckResult`，204 与失败分离）、`flow.py`
（缓存按结果分支、设备名拒绝、复用检查移入 `asyncio.to_thread`）、
`service/aixcoding/update/__init__.py`（导出）、`app/aixcoding/update/__init__.py` 与
`runner.py` 与 `mock/update/server.py`（docstring / 注释）。

**新增用例**：B1 四条（204 清缓存候选、204 清强更、SKIPPED 不读不清、204 保留
`skipped_version`）、F1 两条（未知 platform / architecture 放行）、F5 三条（成员路径、
URL basename、解压路径拒绝设备名）；`test_client.py` 断言改按 `CheckOutcome` 判定。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock aixcoding/tests/logging_coverage -q`
  → **218 passed, 2 skipped**（macOS；Windows 的差异来自平台 skipif，评审在 Windows
  观察到 7 skipped，属同一批 POSIX e2e 与 model-catalog 平台用例）
- `uv run ruff check` / `uv run ruff format --check`（9 个文件）→ All checks passed! /
  already formatted
- `uv run python scripts/chrys_test.py --smart --paths <本批 9 个文件>` →
  tests 13795 passed / 9 skipped、architecture 324 passed（PASSED）
- 责任人裁决（2026-12-09，design 修订三十五⑧）：**B3 撤销**「安装完成后自动打开」
  （原文「现在不需要自动打开，因为流程被阻断，目前没法自动」）；**F2 维持现状**，gate
  只拦 `SOURCE`（原文「现在默认就是升级使用原生方式」），`uv`/`pip`/`pipx` 的错配登记为
  已知限制、不加 `InstallFlavor` 档位
- **B2 实施（同日）**：Windows wrapper 改为 `-EncodedCommand`（base64(UTF-16LE)，argv
  全 ASCII）+ `WriteConsoleW`（忽略控制台代码页，重定向/受限环境回退 `[Console]`）；
  五条用户可见文案保持中文（ADR-0010；中途的英文方案已由第二轮评审 N1 撤销，design 修订
  三十五⑪→⑬），`test_runner.py` 的 Windows 用例改为解码脚本后断言，新增
  `test_wrapper_messages_are_chinese` 钉住中文单语。真实控制台渲染无法在 CI 复现；
  `test-plan.md` 第 8 项曾因无 936 实机由**责任人 2026-12-09 裁决跳过**（原文「这个我没有，
  跳过」，design 修订三十五⑫）；第二轮评审在代码页 936 的真机上实测：三条路径退出码正确，
  五条中文文案、中文路径行、系统中文异常消息均可读，上轮乱码消失（design 修订三十五⑬），
  该缺口关闭（证据来自评审方实测，责任人本人未跑）
- **N2/N3/N4 实施（同日，design 修订三十五⑭）**：wrapper 启动握手——脚本第一句写
  `<config_dir>/update-wrapper-started`（Windows 报到只用 cmdlet），`start_update_and_exit`
  先删旧标记再 spawn，标记出现才 `exit_app()`，报到前退出或 10 秒（
  `WRAPPER_STARTED_TIMEOUT_SECONDS`）内未报到则终止 wrapper、返回 False；脚本首行
  `$ProgressPreference = 'SilentlyContinue'`（N3）；缺包 / 启动失败报告合并为一次
  `Write-UpdateMessage` 并统一走 stderr（N4）。新增 7 条用例（见 `test-plan.md` 同日补记）
- **R13 ③ 类豁免新增（责任人 2026-12-09 批准）**：`test_runner.py` 新增 `_NEEDS_POWERSHELL`
  （`skipif(not WIN32)`）及两条真 PowerShell 5.1 e2e（握手、stderr 无 `#< CLIXML`）；
  理由与已尝试的正当路径见 design 修订三十五⑭
- 命令与结果（修订三十五⑭ 后复跑，macOS）：
  - `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock aixcoding/tests/logging_coverage -q`
    → **223 passed, 4 skipped**（2 条跳过为新增的 Windows-only 用例，2 条为 model-catalog
    平台用例）
  - `uv run ruff format` / `uv run ruff check`（本轮 3 个文件）→ All checks passed!
  - `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
    → 三平台 All checks passed!
  - **未验证**：Windows 真机上的握手与 `#< CLIXML` 两项——开发机无 `pwsh`，Windows 脚本
    除结构断言外只有两条尚未真实执行过的 Windows-only e2e（首次执行将是 Windows CI）；
    ⑬ 形态的 936 真机证据早于本次改动，不能沿用于 ⑭
- **F3 裁决（同日，A 方案）**：接受明文 HTTP + 零内容校验 + 执行 OS 安装器（原文「都是在内网，
  外部人员访问不了」「这个保护也不是必须的」）；残余风险与重议条件见 design 修订三十五⑩
- 未在本轮改动内：F4/F6/F8（既有登记）

### 2026-12-22 修订三十六处置（直接下发原生安装包，移除 zip 解压）

**范围**：后端 `artifact.url` 直接返回平台原生安装程序（Windows `.exe`/`.msi`、macOS
`.pkg`、Linux `.deb`/`.rpm`），不再包一层 zip。`src/chrys/app/aixcoding/update/flow.py`：
`_package_problem` 改为安装程序后缀 + ≥1024 字节 + 容器 magic 校验（拒绝 `.zip`/
`.tar.gz`、HTML 冒充、错 magic、`aixcoding-cli.exe`）；`_download_package` 下载校验后
直接返回安装程序；删除 `_unpack_installer`、`_safe_member_path`、`_is_installer_member`、
`_member_name` 及 zip 常量；`_drop_cached_package` 保留旧 `unpacked/` 清理；
`_write_package_meta` 只写 `version`/`package`/`url`/`downloaded_at`。`runner.py` 的平台
启动逻辑（macOS `open` / Linux `xdg-open` / Windows `Start-Process`）不变，仅同步注释。
mock：默认 `artifact.url` 改为 `release-installers-<platform>-v<version>.<ext>`，
假字节带对应 magic；旧 zip/tar.gz 路由保留；README 同步。

**文档同步**：design.md 修订三十六、requirements/test-plan/plan/self-review/manual-testing/
verification 与本轮同步；mock README 同步。零上游文件、R2 清单未变、零登记号、零新增豁免。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock/test_update_server.py aixcoding/tests/logging_coverage -q -n0`
  → **186 passed, 2 skipped**
- `uv run ruff check` / `uv run ruff format --check`（5 个 Python 改动文件）→
  All checks passed! / already formatted
- `uv run ty check --error-on-warning --python-platform linux src/chrys/app/aixcoding/update src/chrys/app/aixcoding/update/flow.py src/chrys/app/aixcoding/update/runner.py`
  → All checks passed!
- `uv run python aixcoding/tools/check_docs.py --closure` → check_docs: OK
- `uv run python aixcoding/tools/gen_customizations.py --strict` → check OK — 164
  registration row(s) / 251 marker(s) across 29 design(s), 27 retired id(s), 0 warning(s)
- `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` → OK（upstream_changed=0）
- `uv run python aixcoding/tools/verify.py --custom-full` → 1833 passed, 49 skipped,
  6 failed；失败全部来自 `aixcoding/tests/telemetry/test_binary_cd.py`（本机无 `sha256sum`，
  环境问题，与本轮改动无关）。

**未验证**：真实 Windows/macOS/Linux 安装器端到端弹窗启动（需对应 OS 环境与真实后端）；
本轮无摘要校验与明文 HTTP 残余风险沿用修订二十四/三十五口径不变。

**2026-12-22 评审后处置（Approve，无 blocker）**：两条非阻塞观察已落盘——
① `_safe_url_basename` 兜底边界在 design 修订三十六⑧ 与代码 docstring 明确：仅无 basename
时按平台补安装程序后缀，有 basename 但无安装程序后缀（如 `/download`）不猜扩展名、由
`_package_problem` 后缀白名单拒绝；② `runner.py` 模块 docstring 修订号补为
`revisions 33/34/36`。复查：`check_docs.py --closure` → OK；`ruff check` /
`ruff format --check`、`ty check` 改动路径通过；`git diff --check` 通过。

### 2026-12-22 PR #195 Peer Review B1/B2 修复（design 修订三十七）

**范围**：`src/chrys/app/aixcoding/update/flow.py`、`aixcoding/tests/auto_update/test_flow.py`。
B1：`_download_package` 拒绝非 200 / `Content-Range`（HTTP 206）与无法解析的
`Content-Length`；声明了 `Content-Length` 时核对实际落盘字节，不符删 `.part` 返回 None；
`_write_package_meta` 记录 `size`（stat 失败/0 不写）；`_cache_problem` 复用前核对 `size`
为正整数且等于当前文件字节数，缺失（修订 36 旧元数据）或不等即与 `_package_problem` 失败
一样删除安装包、`package.json` 与遗留 `unpacked/`，随后重下。B2：平台判定改用
`get_platform().os_name`，`_PLATFORM_INSTALLER_SUFFIXES`（Windows `.exe`/`.msi`、macOS
`.pkg`、Linux `.deb`/`.rpm`）与 `_PLATFORM_DEFAULT_SUFFIXES` 统一管理；下载校验与缓存
复用均按当前平台白名单拒绝跨平台包（未知平台 fail closed）。测试新增 206 / 截短正文 /
>1 KiB 截短缓存 / 无 `size` 旧元数据 / 截短后重下成功 / 跨平台下载与缓存拒绝 / Windows
同版本纠正 URL 后清错缓存重下，`_package_problem` 与兜底后缀按平台参数化；移除
`sys.platform` 测试改用 `_pin_platform`。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock/test_update_server.py aixcoding/tests/logging_coverage -q -n0`
  → **197 passed, 2 skipped**
- `uv run ruff check src/chrys/app/aixcoding/update/flow.py aixcoding/tests/auto_update/test_flow.py`
  → All checks passed!
- `uv run ruff format --check src/chrys/app/aixcoding/update/flow.py aixcoding/tests/auto_update/test_flow.py`
  → 2 files already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台均 All checks passed!
- `uv run python aixcoding/tools/check_docs.py --closure` → check_docs: OK（40 ADR / 65 design / 64 self-review）
- `uv run python aixcoding/tools/gen_customizations.py --strict` → check OK（164 登记 / 251 marker / 29 design / 27 retired / 0 warning）
- `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` → OK（upstream_changed=0）
- `uv run python aixcoding/tools/check_r3_markers.py --base HEAD` → OK（marker_checked=0, exempt=3）
- `git diff --check` → 通过

**未验证**：Windows 真机边界路径（真实 206 网关、跨平台包下发）未实跑，由本地 HTTPX
Mock 传输与平台参数化测试覆盖；完整定制套件本轮未重跑（沿用上一轮环境性 6 failed 口径）。

### 2026-12-22 PR #195 独立复审 N1/N2 及 N3–N8 处置（design 修订三十八）

**范围**：`src/chrys/app/aixcoding/update/flow.py`（`Accept-Encoding: identity`、
`_replace_partial` 同名目录阻塞清理、平台闸门注释与 `Content-Length` 防护边界说明）、
`aixcoding/mock/update/server.py` 与 README（`.msi` OLE / `.rpm` magic 假包）、
`aixcoding/tests/auto_update/test_flow.py`（`httpx.MockTransport` gzip 协商、
小写 `content-range`、同名目录清理重试、`httpx.Headers` fake、mock 假包平台参数化、
autouse 默认目录改 `tmp_path`）、`aixcoding/tests/auto_update/test_runner.py`
（`.msi` `Start-Process`、Linux `.rpm` `xdg-open` 断言）、批次六件文档与 design 修订三十八。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock/test_update_server.py aixcoding/tests/logging_coverage -q -n0`
  → **206 passed, 2 skipped**
- `uv run ruff check src/chrys/app/aixcoding/update/flow.py aixcoding/mock/update/server.py aixcoding/tests/auto_update/test_flow.py aixcoding/tests/auto_update/test_runner.py`
  → All checks passed!
- `uv run ruff format --check`（同上 4 文件）→ 4 files already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台均 All checks passed!
- `uv run python aixcoding/tools/check_docs.py --closure` → check_docs: OK（40 ADR / 65 design / 64 self-review）
- `uv run python aixcoding/tools/gen_customizations.py --strict` → check OK（164 / 251 / 29 / 27 / 0）
- `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` → OK（upstream_changed=0）
- `uv run python aixcoding/tools/check_r3_markers.py --base HEAD` → OK（marker_checked=0, exempt=3）
- `git diff --check` → 通过

**未验证**：真实 Windows `.msi` shell 关联启动与 Linux `.rpm` 桌面关联启动未实机
验证（命令串与平台分支已断言，列为 design 修订三十八已知限制）；真实 gzip 协商网关
以 `httpx.MockTransport` 本地协商模拟覆盖（无真实网络）；完整定制套件本轮未重跑。

### 2026-12-22 PR #195 第二轮评审 B3 修复（design 修订三十九）

**范围**：`flow.py` `Content-Length` 改用 `response.num_bytes_downloaded`（原始传输字节）
核对，落盘与 `package.json::size` 保持解码后字节；`Accept-Encoding: identity` 作为
请求偏好保留。测试 `test_complete_streamed_installer_is_ready_and_reused` 参数化
`identity`/`gzip`（`httpx.MockTransport` + `httpx.ByteStream`），验证完整流式 200
首次就绪 1 次、落盘内容一致、`size=8192`、请求头 identity、二次同版本复用不再请求；
原 N1 协商用例 fake 改 `ByteStream`。requirements / test-plan / manual-testing /
self-review / plan 与 design 修订三十九同步。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock/test_update_server.py aixcoding/tests/logging_coverage -q -n0`
  → **208 passed, 2 skipped**
- `uv run ruff check`（flow.py / server.py / test_flow.py / test_runner.py）→ All checks passed!
- `uv run ruff format --check`（同上 4 文件）→ 4 files already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台均 All checks passed!
- `uv run python aixcoding/tools/check_docs.py --closure` → check_docs: OK
- `uv run python aixcoding/tools/gen_customizations.py --strict` → OK
- `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` → OK（upstream_changed=0）
- `uv run python aixcoding/tools/check_r3_markers.py --base HEAD` → OK（marker_checked=0, exempt=3）
- `git diff --check` → 通过

**未验证**：生产/真实网关是否压缩及真实网络下载未实跑（以 `MockTransport` +
`ByteStream` 本地流式响应覆盖 identity 与 gzip 两种编码）；完整定制套件本轮未重跑。

### 2026-12-22 PR #195 第三轮评审 B4 修复（design 修订四十）

**范围**：`flow.py` 下载改为 `tempfile.mkstemp` 同目录私有 `.part`（`_create_partial`），
`_unlink_quietly` 支持 `Path | None`；`_replace_partial` 仅在源 `.part` 仍存在且目标为
同名目录（非符号链接）时清理重试，其余替换异常上抛并保留既有目标。测试新增
`test_concurrent_downloads_never_delete_the_published_installer`（线程事件交错）、
`test_failed_replace_preserves_an_existing_installer`（`PermissionError`）、
`test_replace_partial_missing_source_preserves_the_target`；N5 同名目录用例断言无
`*.part` 残留。docs/requirements/test-plan/manual-testing/self-review/plan 与 design
修订四十同步。

**命令与结果（R8）**：

- `uv run pytest aixcoding/tests/auto_update aixcoding/tests/mock/test_update_server.py aixcoding/tests/logging_coverage -q -n0`
  → **211 passed, 2 skipped**
- `uv run ruff check src/chrys/app/aixcoding/update/flow.py aixcoding/tests/auto_update/test_flow.py`
  → All checks passed!
- `uv run ruff format --check`（同上 2 文件）→ 2 files already formatted
- `uv run ty check --error-on-warning --python-platform {darwin,linux,win32} src/chrys`
  → 三平台均 All checks passed!
- `uv run python aixcoding/tools/check_docs.py --closure` → check_docs: OK
- `uv run python aixcoding/tools/gen_customizations.py --strict` → check OK（164 / 251 / 29 / 27 / 0）
- `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` → OK（upstream_changed=0）
- `uv run python aixcoding/tools/check_r3_markers.py --base HEAD` → OK（marker_checked=0, exempt=3）
- `git diff --check` → 通过

**未验证**：真实多实例并发发生于生产环境的概率未测（以线程事件确定交错复现 B4）；
生产网关/真实安装器端到端未实跑；完整定制套件本轮未重跑。
