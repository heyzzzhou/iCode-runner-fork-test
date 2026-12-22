# 测试计划：TUI 自动更新流程（auto-update）

> 活文档：随时更新、不签认；测试方案随 design 签认生效。

## 覆盖矩阵（验收标准 → 测试入口）

| requirements 验收 | 测试入口（文件::用例组） | 类型 |
|---|---|---|
| 检测契约（四参数/200/204/304/400/forceUpgrade/garbage） | `test_client.py`（mock server 测试桩真起） | 契约 |
| tier 与 `[update].base_url` 优先级 | `test_client.py` | 契约 |
| 15s 总超时不变量 | `test_client.py`（slow 模式 + 时钟断言） | 行为锚定 |
| 缓存持久化 / 跳过版本持久化（修订 32：D2 双临时文件用例已删） | `test_state.py` | 单元 |
| 显示判定（新鲜/缓存同一规则：等于运行版本不弹、已跳过不弹、否则弹；残留 D2 文件不拦） | `test_flow.py` | 单元 |
| 每次检查的主通道日志（请求行 + 结果行；204 也不算失败） | `test_client.py` / `logging_coverage` | 契约 |
| 弹框三选项 + 强更单选项不可取消（Esc/backdrop） | `test_dialog.py`（Textual pilot） | 行为锚定 |
| gate 矩阵（开关/CI/serve/pytest/SOURCE） | `test_flow.py` | 单元 |
| 缓存重显判定与状态迁移 | `test_flow.py` | 单元 |
| wrapper 命令 per-OS 构造（等待前缀/失败追加序/零删除操作/relaunch） | `test_runner.py`（非当前平台 skipif，R13 见 design §10） | 契约 |
| 等待-执行-重启序（端到端） | `test_runner.py`（假命令写标记文件）+ Windows 实机冒烟 | 集成+手工 |
| 上游零回归 / strict 零漂移 | `pytest aixcoding/tests` + `gen_customizations --strict` + Smart Test | 门禁 |

> 2026-11-12 补记（design 修订十八）：`test_client.py` 的
> `test_tier_bases` 中 local 期望改为 `http://127.0.0.1:7778`
> （无 `/csas`），三处 mock 夹具 `_point_at` 不再补前缀；
> `test_update_server.py` 全部用 `RELEASE_ROUTE` 常量构造 URL，
> 随 `API_PREFIX` 自动跟随、无需改动。dev/prod 期望值与显式
> `base_url` 覆盖用例均不变（部署前缀保留）。手工冒烟 1 的
> 「local tier + mock」口径不变，仅端点路径少一层 `/csas`。

> 2026-11-12 补记（design 修订十七，活文档追加）：上表「弹框三选项
> + 强更单选项不可取消（Esc/backdrop）」扩张为**两种变体统一严格
> 模态**。`test_dialog.py` 现覆盖：普通版三选项、强更单选项、
> `test_escape_does_not_close_either_variant`（两种变体按 Esc 后
> `answers == []` 且弹框仍在）、
> `test_backdrop_click_does_not_close_either_variant`（两种变体
> `dismiss_on_backdrop is False` + `pilot.click(offset=(0,0))` 后
> 不产生回答）、按钮回答与重复 dismiss 恰好一答。手工冒烟 2
> 「强更单选项 + Esc/点击外部不关」仍成立（单选项实测已做）；
> 新增冒烟口径：普通版本按 Esc / 点击外部同样不关，只能经按钮退出
> （design 修订十七，待责任人实机复核）。本批 R13 豁免清单仍为
> 2 类，未新增。

> 2026-11-12 补记（design 修订十九，Peer Review 推荐方案 A）：
> `test_runner.py` 三处 `skipif(WIN32)` 的 reason 由「Windows twin
> runs on Windows CI」改为如实口径——POSIX 三条 `file://` e2e
> 并无 Windows 同构孪生，Windows CI 仅覆盖
> `test_windows_wrapper_shape` 命令串断言，真实 console
> 等待-执行-重启链路仍属手工冒烟 8。上表「等待-执行-重启序
> （端到端）」的 Windows 列口径不变；用例数量、断言内容与
> R13 豁免条目数均未变（仅改 reason 文本）。

> 2026-12-03 补记（design 修订二十一，更新流程整体改造）：
> 覆盖矩阵按新流程补列——
> - **检查频率**：「24h 节流」行退役，`test_flow.py::
>   test_fresh_check_happens_on_every_start` 钉每次启动真实检查
>   （`CHECK_INTERVAL_SECONDS` 常量删除，`test_state.py` 同步）；
> - **下载/复用/校验**（修订二十一③④）：`test_flow.py` 新增
>   `test_confirm_downloads_then_ready_dialog_then_starts`（下载 →
>   就绪弹窗 → wrapper 传 `package_path/sha256/version`）、
>   `test_same_version_package_is_reused_without_a_download`（同版本
>   已校验包免下载）、`test_download_failure_notifies_and_never_tallies`
>   （下载失败通知 + 不计 D2）、`test_sha256_mismatch_drops_the_package_and_stops`
>   （校验失败删包不盖章）、`test_ready_dialog_answer_is_the_only_install_trigger`；
> - **就绪弹窗**（修订二十一①「这里只有确认」）：`test_dialog.py` 新增
>   `test_ready_dialog_is_confirm_only`（单按钮/Esc 不关/backdrop 不关）
>   与 `test_ready_dialog_keeps_the_strict_modal_and_labels`；
> - **client**：`test_client.py` 新增 manifest `artifact.sha256` 三分支
>   （真摘要/旋钮覆盖/drop 后为空），`artifact.url` 断言改按平台
>   `artifact_url_for(sys.platform)`；
> - **wrapper 本地包安装**（修订二十一⑤⑥）：`test_runner.py` 重写——
>   命令构造断言改为 `Expand-Archive/tar+unzip/aixcoding-cli install/
>   Get-FileHash|shasum` 与 FAKE_INSTALL 分支；e2e 改用**真 tar.gz 假包**
>   （`install` 写标记）覆盖 成功/安装失败/sha 不匹配/包缺失 四路径 +
>   `test_wrapper_fake_install_skips_the_install_and_marks`；
>   `commands.py` 镜像根两条测试随模块删除。
> - mock 侧：`aixcoding/mock/update/server.py` 新增假包路由与
>   `artifact_sha256` 旋钮（假包字节确定性，摘要跨请求稳定）。
> R13 豁免仍 2 类，零新增；门禁实测 2026-12-03：ruff check/format 过、
> `pytest aixcoding/tests/auto_update/` 86 passed、ty 三平台过、
> `--strict` 130/205/22/24/0、`check_docs --closure` OK、
> `check_r2_diff --base HEAD` OK（R2 清单未变）。

> 2026-12-04 补记（design 修订二十二，Windows「驱动器不存在」处置）：
> `test_runner.py` 按修复面更新——
> - **重启目标校验**（修订二十二④）：新增
>   `test_windows_relaunch_snippet_validates_a_bare_command`（裸命令名走
>   `Get-Command` 探测 + Start-Process + hint 兜底）、
>   `test_windows_relaunch_snippet_validates_an_absolute_path_with_dotnet`
>   （绝对路径走 `[IO.File]::Exists`，注释钉住「Test-Path 对失效盘抛
>   DriveNotFound」）；原 `uses_start_process` 用例被两者取代；
> - **fallback 目录**（修订二十二③）：新增
>   `test_windows_fallback_dirs_use_the_install_layout`
>   （`%LOCALAPPDATA%\chrys\bin` + 候选名 `aixcoding-cli.exe`/`chrys.exe`）
>   与 `test_posix_fallback_dirs_keep_the_installer_locations`（POSIX 不变）；
> - **Windows 安装目录优先**（修订二十二⑤）：新增
>   `test_relaunch_argv_on_windows_prefers_the_install_dir_over_path`
>   （PATH 命中映射盘残留条目也不胜出）；POSIX `which`→裸命令名用例不变；
> - **记账健壮化**（修订二十二①②）：`test_windows_wrapper_shape` 改断言
>   `try { Add-Content -LiteralPath`（tally 不掩盖安装失败）与
>   `Add-Content -Path` 全脚本零出现（通配符面收口）、
>   `Expand-Archive/Get-FileHash -LiteralPath`；POSIX shape 补
>   `2>/dev/null || true` 断言。
> 门禁实测 2026-12-04：auto_update **90 passed**（+4）、ruff/format 过、
> ty 三平台过、`--strict` 计数不变、check_docs/check_r2_diff OK。

> 2026-12-04 补记（design 修订二十三，评审意见处置 P1-P6）：
> - **mock 契约测试补入门禁**（P1）：`aixcoding/tests/mock` 自此随批跑，
>   `test_update_server.py` 两处集合断言纳入 `sha256` + 新增两条专项
>   （外域 URL 无摘要 / 旋钮覆盖）；
> - **client 脏应答**（P2）：`test_silent_branches_return_none` 新增
>   `absolute-path-version` / `traversal-version` / `non-http-artifact-url`
>   三条静默用例；
> - **runner 形态**（P4/P5）：POSIX shape 补 `mkdir -p "$(dirname …)"`
>   引号断言；两平台补「校验先于解包」顺序断言
>   （`index(shasum|Get-FileHash) < index(tar -xzf|Expand-Archive)`）。
> 门禁实测 2026-12-04：auto_update + mock **182 passed, 2 skipped**、
> ruff/format/ty 三平台/`--strict`/check_docs/check_r2_diff 全过。

> 2026-12-04 补记（design 修订二十四，`artifact.sha256` 退役）：
> 摘要相关用例删除或改写——client 三条（真实摘要/旋钮覆盖/drop 后为空）、
> flow 一条（校验不匹配删包）、runner 两条（reparse 形态/真包 e2e 不匹配）
> 与 mock 两条（外域无摘要/旋钮覆盖）全部移除；runner 摘要形态断言改为
> 「两平台脚本不含 shasum/Get-FileHash」的新用例与 Windows shape 断言。
> P2 的脏应答三条、P4、修订二十二全部用例保留。门禁实测：auto_update +
> mock **174 passed, 2 skipped**（−8 摘要用例）、其余门禁全过；本地全链路
> 演示去摘要步骤后实跑通过。

> 2026-12-04 补记（design 修订二十五，第二轮评审 N1/N2）：
> `test_flow.py` +2——`test_cached_fallback_confirm_without_a_package_notifies`
> （缓存回退：展示 → 确认 → 通知 → 不下载 → 不进就绪框 → 不启动安装）
> 与 `test_safe_url_basename_reserves_the_metadata_file`
> （`package.json`/`.`/`..`/无文件名 → 固定名）。门禁实测：auto_update +
> mock **176 passed, 2 skipped**。

> 2026-12-07 补记（design 修订 32/33/34，更新流程再改造；上表 18/19 行与
> 「关键夹具」「手工冒烟」的旧口径作废，以本条为准）：
> - **矩阵 18 行退役重写**：「wrapper 命令 per-OS 构造（等待前缀/失败追加序/
>   零删除操作/relaunch）」→ `test_runner.py` 现覆盖**原生安装器启动语义**：
>   `posix_installer_snippet`/`windows_installer_snippet`（`open`/`xdg-open`/
>   `Start-Process -ErrorAction Stop`）、`build_wrapper` 按平台选启动器、等待
>   父进程退出（`kill -0`/`Get-Process`）、fake-install 演练（含 Windows
>   `CreateDirectory`）、缺包与启动失败两条报错路径、"归档机制已消失"反向断言、
>   `sh -n` 语法回归；`start_update_and_exit` 的"spawn 成功才退出 / 失败不退出"
>   两分支，以及 `spawn_wrapper` 分离；
> - **矩阵 19 行退役**：「等待-执行-**重启**序」不再存在（修订 33 取消 `-s`
>   会话恢复与重启）。等价项＝「等待父进程 → 启动安装器」的 e2e
>   （`test_wrapper_launches_the_package_after_the_parent_exits`、
>   `test_wrapper_reports_a_missing_package`、
>   `test_wrapper_reports_a_launch_failure`、fake-install 两条），Windows
>   真实 console 仍属手工冒烟 8；
> - **新增矩阵项（修订 34）**：zip 形态校验（`_package_problem`：扩展名 /
>   ≥1024 字节 / `PK\x03\x04` / 包内含安装程序成员 / 排除
>   `aixcoding-cli.exe`）、解压（`_unpack_installer`：最浅安装程序、
>   `..`/盘符/symlink 拒绝且不留残迹）、复用再校验（归档缓存被删、截断 zip
>   失效、反斜杠元数据归一）、下载后返回解压出的安装程序、artifact
>   平台/架构不符静默跳过、mock 假包契约（≥1 KiB、内含安装程序、喂给
>   `_package_problem` 为 None）；
> - **关键夹具**：`file://` 假安装脚本（144-145 行）**删除**——wrapper 不再
>   执行包内 install；e2e 改用"假启动器写标记文件"（`sh -c 'echo ok > …'`）与
>   直接给定的安装程序路径；
> - **手工冒烟**：3 改为「下载 → 就绪弹框 → 退出并安装 → 安装器向导出现
>   （`AIXCODING_UPDATE_FAKE_INSTALL=1` 时写 `update-fake-install-ok` 且不启动
>   安装器）」；4 改为「校验失败（HTML 冒充 zip / 截断 zip）→ 通知且不弹框、
>   坏包被删」；5（旧失败计数/skip-today）**删除**（修订 32 已退役）；
>   8 改为「Windows 实机同 3（安装器弹出）与 4」；
> - 门禁实测 2026-12-07：auto_update **92 passed**；auto_update + mock +
>   logging_coverage **208 passed, 2 skipped**；ruff check/format、ty 三平台、
>   `--strict`、`check_docs --closure`、Smart Test（改动路径）全过——
>   tests 13795 passed / 9 skipped、architecture 325 passed。

## 关键夹具

- **mock server 桩**：`from aixcoding.mock.update.server import MockUpdateConfig,
  create_server`，`port=0` 起随机端口；`/debug/config` 切模式（update/no_update/
  error/garbage/force_update/force_upgrade/drop_fields/slow_ms）——README 契约全覆盖；
- **状态隔离**：`config_dir=tmp_path`（aixcoding/tests conftest 同构）+
  `state._now` 时钟注入；
- **gate 注入**：`monkeypatch.setenv/delenv`（CI / PYTEST_CURRENT_TEST /
  AIXCODING_ENVIRONMENT）+ flavor stub；
- ~~**假更新命令**（修订八形态）：`file://` 假安装脚本（成功 `echo ok` / 脚本
  `exit 1` / 下载目标不存在三条路径），断言执行顺序与失败计数。~~
  **〔已作废 2026-12-07（修订 33）〕** wrapper 不再执行包内 install、也不再记
  失败计数；e2e 现用"假启动器写标记文件"与直接给定的安装程序路径（见上方 12-07
  补记「关键夹具」）。

## 平台豁免（R13）

- `test_runner.py` Windows 专属命令构造断言：`skipif(sys.platform != "win32")`——
  被测 `cmd /c` 序列语义依赖 Windows 真实 console 行为，跨平台 shell 不能等效；
  批准指向＝design.md 签认（与 internal-installer POSIX skip 同构，就地注释留痕）。
- POSIX 侧同构 `skipif(sys.platform == "win32")`。
- 本批 R13 豁免共 2 类（R13 ②类 lint：C173 `pyproject.toml` 目录级条目；
  R13 ③类测试：本节平台 skipif）。`self-review.md` R13 项已追加补记汇总
  两类；PR 变更导览「新增豁免清单」须逐条列 2 条（见 plan.md 待办）。
- 修订十九仅改 `skipif` 的 reason 文本，skip 条件、豁免类别与条目数
  （C173 + 本节平台 skipif 共 2 类）零变更；`pyproject.toml` 的
  C173 就地注释零改动。
- 〔2026-12-09 新增，design 修订三十五⑭〕`test_runner.py` 真 PowerShell 5.1 e2e：
  `skipif(not WIN32)`（`_NEEDS_POWERSHELL`），覆盖
  `test_windows_wrapper_signs_in_before_the_parent_exits` 与
  `test_windows_wrapper_reports_a_missing_package_without_clixml_noise`。理由：真实控制台
  只有 Windows 才有，`-EncodedCommand` 脚本在 POSIX 上无法等效运行；已尝试的正当路径＝
  解码脚本后的结构断言，它钉不住握手时序与 stderr 上的 `#< CLIXML` 噪声。批准指向＝责任人
  2026-12-09 批准、design 修订三十五⑭，就地注释留痕于 `_NEEDS_POWERSHELL` 定义处。
  本批豁免清单由 2 条增至 3 条（类别仍为 R13 ② / ③ 两类）。这两条在非 Windows 平台跳过，
  首次真实执行为 Windows CI；它们不断言中文文案（重定向下编码随控制台代码页）。

## 手工冒烟（verification.md 落证据）

1. local tier + mock `{"version": "999.0.0"}` → 启动弹框 → 三选项逐项；**已做**
   （2026-11-11，含"下次提醒"下次启动再弹、"跳过此版本"持久化实测）；
2. `force_upgrade=true` → 单选项，Esc/点击外部不关；**已做**（单选项实测）；
3. ~~假更新命令替身 → 立即更新 → 观察退出-执行-relaunch（含 `-s` 恢复会话）~~
   **〔已作废 2026-12-07（修订 33）〕**；现行：下载 → 就绪弹框 → 退出并安装 →
   安装器向导出现（macOS `open` / Linux `xdg-open` / Windows UAC）；未做；
4. ~~假命令 `exit 1` → 失败提示且不重启，失败计数文件追加一行~~
   **〔已作废 2026-12-07（修订 33）〕**；现行（修订 34）：HTML 冒充 zip /
   截断 zip / 包内无安装程序 → 通知且不弹就绪框、坏包被删；安装器**启动**失败
   → 终端三行错误（无法启动安装程序 / 安装包：路径 / 条件式提示）；未做；
5. ~~连续 3 次失败后启动 → 创建 skip-today 标记、删除计数文件、通知"今日跳过、
   明日再试"，当日后续启动全天无检查；删除标记重启 → 立即恢复~~
   **〔已作废 2026-12-07（修订 32）〕** 失败闸已整体退役；
6. 弹框键盘：Tab/方向键切换 + 聚焦实心高亮随焦点移动；**已做**（修订十二
   终审通过，2026-11-11）；
7. 弹框时机：引擎构建完成后立即出现（修订十三两阶段等待）；**已做**；
8. Windows 实机同 1-5。**已由第二轮评审在代码页 936 真机实测通过**（缺包 / 启动失败 /
   假安装三条路径退出码正确，五条中文文案与中文路径行可读 —— 修订三十五⑬）。责任人
   2026-12-09 曾因无 936 实机裁决跳过本人实测（修订三十五⑫），证据来自评审方实测。
   〔2026-12-07 更正〕3-5 已按上方新口径替换，Windows 实机现同 3（安装器弹出）
   与 4（校验失败删包），不再有 relaunch / 失败计数项。

> 2026-12-09 补记（design 修订三十五，PR #166 评审 B1/F1/F5/F7/F9）：
> `test_flow.py` +5——`test_no_update_answer_clears_a_cached_candidate`（缓存
> 999.0.0 + 新鲜 204 → 不弹、无通知、`latest`/`force_upgrade` 落盘清空）、
> `test_no_update_answer_clears_a_withdrawn_forced_candidate`（撤回的强更不再每次
> 启动都弹）、`test_skipped_check_neither_offers_nor_clears_the_cache`（参数不可
> 构造 → 不读不写）、`test_no_update_answer_leaves_the_user_skip_record`（版本级
> 跳过记录保留）、`test_unpack_refuses_a_device_named_installer`（F5 解压路径），
> 另 +2 条 `_safe_member_path` / `_safe_url_basename` 的设备名用例；
> `test_client.py` 全部断言改按 `CheckOutcome`，静默分支用例更名
> `test_silent_branches_report_their_outcome`，并 +2 条未知拼写放行用例
> （`solaris` / `riscv64`）。
> 同日 B2 补记：`test_runner.py` 的 Windows 用例改为先解码 `-EncodedCommand`
> 再断言（argv 无任何非 ASCII、脚本含 `WriteConsoleW` / `Write-UpdateMessage`、
> 文案齐全、无 `Write-Host`），命令串不再直接断言；五条文案保持中文（ADR-0010，
> 修订三十五⑪→⑬），新增 `test_wrapper_messages_are_chinese`；Windows 实机冒烟曾因
> 无 936 实机由责任人裁决跳过（修订三十五⑫），后经第二轮评审在代码页 936 真机实测
> 通过（修订三十五⑬）。
> 门禁实测：auto_update + mock + logging_coverage **218 passed, 2 skipped**；
> ruff/format/ty 三平台/check_docs 全过。
>
> 2026-12-09 补记（design 修订三十五⑭，第二轮评审 N2/N3/N4）：
> `test_runner.py`——新增 `test_wrapper_signs_in_before_the_parent_exits`（POSIX e2e：
> 父进程仍存活时已启动标记已写出）、`test_start_update_and_exit_removes_a_stale_marker_before_spawning`
> （spawn 时刻旧标记已不存在，且无新报到则不退出）、
> `test_start_update_and_exit_keeps_the_session_when_the_wrapper_dies_early`（报到前退出
> 不退出程序）、`test_start_update_and_exit_stops_a_wrapper_that_never_signs_in`（超时终止
> wrapper，不退出程序）；`test_start_update_and_exit_starts_the_wrapper_then_exits` 的假进程
> 改为带 `poll` / `kill` / `wait` 并在 spawn 时写标记，另断言标记读后清除；
> `test_windows_wrapper_shape` 追加四条结构断言：首行为
> `$ProgressPreference = 'SilentlyContinue'`（N3）、报到先于等待循环（N2）、报到只用 cmdlet
> （N2）、`Write-UpdateMessage ` 恰三次调用且以 `-join "`r`n"` 合并（N4）。
> `test_coverage.py` 新增 `test_wrapper_silent_error_double_write`（握手超时：主通道一条
> ERROR、原因只在 detail）。
> 第 4 项的"终端三行错误"口径不变：仍为三行，只是由一次写入给出。
> 真 PowerShell 下的"stderr 不含 `#< CLIXML`"与握手本身由两条 Windows-only e2e 覆盖
> （`_NEEDS_POWERSHELL`，R13 ③ 类豁免经责任人 2026-12-09 批准，见「平台豁免（R13）」）；
> 这两条在 macOS 上跳过，尚未在任何 Windows 环境真实执行过。
> 门禁实测：auto_update + mock + logging_coverage **223 passed, 4 skipped**（macOS；
> 2 条跳过为新增的 Windows-only 用例，2 条为 model-catalog 平台用例）；ruff/format/ty
> 三平台全过。
>
> 2026-12-22 补记（design 修订三十六，直接下发原生安装包）：
> - **新增/改写矩阵项**：`_package_problem` 直接安装包校验（后缀 `.exe/.msi/.pkg/.deb/.rpm`、
>   ≥1024 字节、按后缀比对容器 magic；旧 `.zip`/`.tar.gz`、HTML 冒充、错 magic 与
>   `aixcoding-cli.exe` 均拒）；`_download_package` 下载后直接返回安装包（无解压）；
>   `_safe_url_basename` 无文件名兜底按平台带安装包后缀、设备名拒绝；
>   复用每次启动重验直接安装包，旧归档缓存（含 `unpacked/`）删除，元数据拒绝 `../`；
>   mock 默认 URL 直接返回安装包（≥1 KiB、带平台 magic，非 zip），跨模块假包断言
>   直接喂给 `_package_problem` 为 None；旧 zip 包下载/复用被拒。
> - **退役矩阵项**：修订 34 的 zip 成员/解压/zip-slip 用例随解压链路删除；
>   手工冒烟 4 的"HTML 冒充 zip / 截断 zip / 包内无安装程序"改为"HTML 冒充 `.deb` /
>   错 magic / 截断安装包 → 通知且不弹就绪框、坏包被删"；冒烟 5 仍退役。
> - **门禁实测**：auto_update + mock + logging_coverage **186 passed, 2 skipped**；
>   ruff check / format、ty（改动路径）全过；完整定制套件 `verify.py --custom-full`
>   1833 passed / 49 skipped / 6 failed（仅 `telemetry/test_binary_cd.py` 因本机无
>   `sha256sum`，与本批无关）。
>
> 2026-12-22 补记（design 修订三十七，PR #195 评审 B1/B2 修复）：
> - **B1 矩阵项**：`_download_package` 拒绝 HTTP 206 + `Content-Range` 片段、拒绝
>   正文短于 `Content-Length` 的响应（均删 `.part`、不落正式包）；确认下载后元数据
>   `size` 等于文件字节数；`_find_ready_package` 拒绝下载后被截短但 >1 KiB 且头有效的
>   缓存、拒绝缺少 `size` 的修订 36 旧元数据（连同 `package.json`/遗留 `unpacked/`
>   删除）；流程级：截短缓存被删后同一流程重下成功（`test_truncated_cache_is_dropped_and_downloaded_again`）。
> - **B2 矩阵项**：`_package_problem` 按平台参数化正反（Windows 允许 `.exe`/`.msi`、
>   macOS 仅 `.pkg`、Linux `.deb`/`.rpm`，其余后缀拒绝）；`_download_package` 在
>   Windows 拒绝 `.deb` 并删除；`_find_ready_package` 拒绝跨平台缓存；流程级：Windows
>   同版本错误平台缓存被删并下载纠正 URL（`test_wrong_platform_cache_is_dropped_and_the_corrected_url_downloaded`）；
>   `_safe_url_basename` 平台兜底后缀按 `windows/macos/linux` 参数化（改用
>   `get_platform().os_name`，测试不再改 `sys.platform`）。
> - **门禁实测**：auto_update + mock + logging_coverage **197 passed, 2 skipped**；
>   ruff check / format、ty 三平台（darwin/linux/win32）全绿。
>
> 2026-12-22 补记（design 修订三十八，PR #195 独立复审 N1/N2/N3–N8 处置）：
> - **N1 矩阵项**：`_download_package` 固定发送 `Accept-Encoding: identity`；新增
>   `test_download_requests_identity_and_accepts_a_gzip_negotiated_installer`
>   （`httpx.MockTransport` 按请求头协商 gzip/identity，验证请求头为 identity 且完整
>   落盘）；部分响应参数化补小写 `content-range` 与 `httpx.Headers` 大小写不敏感。
> - **N2 矩阵项**：`test_the_mock_installer_passes_the_client_check` 按平台参数化覆盖
>   mock 的 `.deb`/`.rpm`/`.pkg`/`.exe`/`.msi` 字节与 magic；`test_runner.py` 新增
>   `.msi` 的 `Start-Process` 断言与 Linux `.rpm` 的 `xdg-open` 断言；真实 `.msi`
>   shell 关联/`.rpm` 桌面关联启动列为已知限制。
> - **N5/N7 矩阵项**：同名目录阻塞目标时下载清理后重试成功
>   （`test_download_clears_a_same_named_directory_before_replacing`）；autouse 测试
>   平台默认目录改用 `tmp_path`。
> - **门禁实测**：auto_update + mock + logging_coverage **206 passed, 2 skipped**；
>   ruff check / format、ty 三平台全绿。
>
> 2026-12-22 补记（design 修订三十九，PR #195 第二轮评审 B3 修复）：
> - **B3 矩阵项**：`test_complete_streamed_installer_is_ready_and_reused` 参数化
>   `identity`/`gzip`，用 `httpx.MockTransport` + `httpx.ByteStream` 模拟真实流式 200
>   （gzip 用例服务端无视 identity 强制压缩）：首次就绪框 1 次、落盘内容等于原始包、
>   元数据 `size=8192`、请求头 identity；第二次同版本复用不再请求、就绪框第 2 次。
> - **N1 用例同步**：`test_download_requests_identity_and_accepts_a_gzip_negotiated_installer`
>   fake 传输改用 `httpx.ByteStream`，与 `num_bytes_downloaded` 的真实语义一致。
> - **回归矩阵**：206（含小写响应头）、`Content-Range`、非法长度头、传输短正文、
>   >1 KiB 截短缓存、无 `size` 旧元数据、跨平台下载/缓存拒绝与纠正 URL 重下全部保持。
> - **门禁实测**：auto_update + mock + logging_coverage **208 passed, 2 skipped**；
>   ruff check / format、ty 三平台全绿。
>
> 2026-12-22 补记（design 修订四十，PR #195 第三轮评审 B4 修复）：
> - **B4 矩阵项**：`test_concurrent_downloads_never_delete_the_published_installer`
>   （双线程事件交错：A 停在替换前 → B 下载、替换并写元数据 → A 恢复；断言安装包存在、
>   内容一致、`size=8192`、下次复用且无 `.part` 残留）；
>   `test_failed_replace_preserves_an_existing_installer`（`PermissionError` 时原目标
>   内容不变、仅清本任务临时文件）；`test_replace_partial_missing_source_preserves_the_target`
>   （源 `.part` 消失时目标保留）；N5 同名目录用例保留并断言无 `.part`。
> - **回归矩阵**：B1/B2/B3、N1–N8 全部既有用例保持。
> - **门禁实测**：auto_update + mock + logging_coverage **211 passed, 2 skipped**；
>   ruff check / format、ty 三平台全绿。
