# 设计：TUI 自动更新流程（auto-update）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期、确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-11-12
- 确认意见：已确认

> 修订记录：2026-11-11 初版（requirements 五问已全裁决；R12 索引＝0.28
> `src/chrys/aixcoding/update_detection.py` 考古 + ADR-0022 配置契约）。
> 2026-11-11（二）design 级裁决落稿：D1 并存保留、D2 失败计数临时文件机制
> （责任人方案，取代初版"不缓解"回退）、D3 按建议；D4 待域名确认。
> 2026-11-11（三）D2 修订（责任人）：改双临时文件——计数文件仅追加（wrapper 零
> 删除操作），≥3 次时由 flow 创建"今日跳过"标记并清计数；标记存在则全天不做
> 更新检查。
> 2026-11-11（四）D4 定案（责任人）：更新指令域名 `aicoding.s.bocsys.cn`（http，
> 路径＝镜像目录布局考古值）；检测地址不域名化——参考项目既有配置（catalog
> 同构：共享 environment tier 表 + 基础地址拼路径）。
> 2026-11-11（五）D4 修订（责任人）：**弃域名**——镜像根同样从项目基地址派生
> （检测 base 的 origin + 镜像路径），更新指令与检测地址完全同源。
> 2026-11-11（六）实施期 R2 清单缩减（R10：R2 变更须重签）：对话框文案改
> `login.py` 同构的纯字符串常量（aixcoding TUI 既有风格），不走 msg()/i18n
> 流水线——原 R2 2/3 号（locales pot/po）**取消**，R2 收敛为仅 1 号（app.py
> 接线 C172）。
> 2026-11-11（七）本地冒烟逃生门：`AIXCODING_UPDATE_FORCE=1` 仅越过 SOURCE
> 形态 gate（其余豁免不变），供责任人从仓库 checkout 手工驱动弹框链路
> （§3.5）。
> 2026-11-11（八）首次人工冒烟发现包装器缺陷（责任人 2026-11-11 复测"立即
> 更新"）：`curl | bash` 管道退出码取 bash 的——下载失败（404）时空输入
> bash 仍退出 0，wrapper 误判成功并重启 TUI；Windows 同病（`-ErrorAction
> Stop` 原挂在尾部 `Invoke-Expression`，404 为非终止错误穿透）。**弃管道，
> 改"先下载到临时文件、再执行、检查退出码"**（两平台同修，§3.4）；临时
> 文件两分支各自清理，D2 语义不变（wrapper 对 flow 状态文件零删除）。
> 2026-11-11（九）责任人变更弹框语义：③"稍后提醒"改**"下次提醒"**——不再
> 持久化 `asked_at`、不做当日去重，**除"跳过此版本"外每次启动都弹**（强更
> 行为不变）；state 文件 `asked_at` 字段退役（旧文件读取时忽略）。随冒烟
> 反馈加固对话框键盘链路：`on_mount` 显式聚焦"立即更新"（save.py/
> vision_unsupported.py 先例）+ 方向键切换（`ConfirmDialog` 同款
> `switch_focus`，修订九时误以为 Tab 不可靠，修订十二查明真相后两者皆可）。
> 2026-11-11（十）失败输出追加**条件式提示行**（责任人选方案 B）：wrapper
> 与 shell 提示符的先后是竞态（TUI 退出后提示符即回，wrapper 后台输出
> 落在其后且 shell 不重绘；有时 wrapper 先结束则正常）——失败分支在错误
> 信息后追加"如未出现命令提示符，请按回车返回命令行。"（中英文各一行，
> 两平台同构；方案 A 的 exec 改造被否）。runner.py 随之新增文件级
> `# ruff: noqa: RUF001`（中文常量，与 dialog.py/flow.py 同族，R13 待批）。
> 2026-11-11（十一）弹框改等"屏幕栈干净"再弹（`_wait_for_startup_modals`）
> ——**当日即被证伪**：`AgentLoadDialog` 在更新弹框**之后**才压栈，flow
> 启动瞬间栈即"干净"，随后仍被盖住。由修订十三取代。
> 2026-11-11（十二）弹框键盘问题终审（责任人持续报"Tab 不能切换"，埋点
> 定位）：①启动竞态（修订十一之弊）——临时改弹框延迟 30 秒
> （`DIALOG_DELAY_SECONDS`，修订十三去除）；②焦点不可见——实测验证：
> 本 App 的 flat 按钮焦点标记仅为 `text-opacity: 70%` 文字变暗（无反显
> 无背景变化），且**widget 级 DEFAULT_CSS 在本 App 中无论 specificity
> 均输给 chrys.tcss 的 `Button.-style-flat` 规则**——焦点高亮改为
> `DescendantFocus/Blur` 事件驱动的**内联样式**，失焦清内联回落 CSS。
> 高亮外观终审（责任人反馈"选中状态叠加"）：**三按钮静止统一暗色，聚焦
> 按钮独占主变体实心填充**（`tui-button-primary-background/border/
> foreground`，theme.py 已算好）——高亮即"立即更新"的默认观感，随焦点
> 移动。Tab 本身经埋点确认在稳定态一直可循环（责任人 debug 日志实测
> 焦点依次 update-now→later→skip 回绕）。
> 2026-11-11（十三）去除 30s 硬延迟（责任人）：改**两阶段等待**——
> phase 1 等 `AgentLoadDialog` 出现（grace 5s），phase 2 等屏幕栈无
> 任何模态（上界 10min）；弹框在引擎构建完成后立即出现。
> 2026-11-12（十四）R13 集中化（责任人裁决方案①，批准 R2 新增
> `pyproject.toml` 一行）：删 3 个文件级 `# ruff: noqa: RUF001` 与 2 个
> 行内 `# noqa: S603`，改 `[tool.ruff.lint.per-file-ignores]` 单条目录级
> `"src/chrys/app/aixcoding/update/*" = ["RUF001", "S603"]`——与
> catalog-auth-gating 已签先例同构（不新增文件级 noqa、就地注释含理由与
> 批准指向），豁免条目 5→1。§4 R2 表新增第 5 行、§7 登记 C173、
> `--strict` 预期改 111/152/0。**R2 清单变更须责任人本人重签头部签认
> 字段**（AI 不得代填），本条由 AI 追加、git 留痕。
> 2026-11-12（十六）跨批次登记号撞号裁决（责任人原文：「本批后移」）：
> 并行批次 `skills-aixcoding-dirs` 与本批均自 C158 起编号，`--strict`
> 报 2 个 duplicate id。按裁决本批后移——实测当前活跃登记最大 C166、
> C167-C171 已备案撤销且不复用，故两个登记点由 C158/C159 后移为
> **C172/C173**；§4 R2 表、§7 登记表、§12 回滚条目与头部修订（六）/（十四）
> 的引用同步，`runner.py` 注释与四件文档同步。R2 清单（3 个上游文件
> 及各自行数）**未变**，按 DEVELOPMENT §4.1 判定不触发重签，头部签认
> 字段保持责任人 2026-11-12 本人落盘值；责任人 2026-11-12 明确裁决
> **不重签**。本条由 AI 追加、git 留痕。证据见 verification.md
> 「责任人裁决：本批后移」。
> 2026-11-12（十七）弹框退出通道统一（责任人裁决「按 B 执行」）：
> 责任人明确**不推翻 ADR-0005/0010、不支持英文**，文案维持 `login.py`
> 同构的纯中文常量，i18n 例外程序不启动；§3.3:244 的「msg() 借壳
> en fallback + zh-Hans po」属过时快照，仍列 PR 评审期待复核措辞。
> 退出通道改为**两种弹框统一严格模态**：`dismiss_on_backdrop=False`
> 覆盖普通版本（强更版本原已如此）；`action_answer_escape()` 对两种
> 版本均为 noop，保留 `priority=True` binding 吞掉 Esc 防冒泡；按钮
> 成为唯一退出路径。普通版本「下次提醒 / 跳过此版本」仍是显式取消
> 路径，「未保存工作保护」由文案与按钮承载，而非 Esc/背景点击。
> 本条取代 §3.3「Esc/点击外部＝下次提醒」、§9 假设表首行的失效后果、
> §13 验收第 5 条的原口径；原行按 R10 不改写，现行状态以本条与
> verification.md「弹框严格模态（修订十七）」为准。requirements 需求
> 4 / Q5、test-plan 覆盖矩阵、self-review、plan、verification 同步补记。
> 零上游文件、R2 清单（3 个上游文件及行数）未变、零 locales/pot/po、
> 零登记号、零新增豁免；按 DEVELOPMENT §4.1 不触发重签，头部签认
> 字段保持责任人 2026-11-12 本人落盘值。本条由 AI 追加、git 留痕。
> 2026-11-12（十八）local tier 去 `/csas`（责任人裁决「确认只改 mock」
> ＋「local 对应的也去掉」）：`_TIER_BASES["local"]` 由
> `http://127.0.0.1:7778/csas` 改为 `http://127.0.0.1:7778`，与
> `catalog.py::_CATALOG_BASES["local"]`（origin 直出、无前缀）同构；
> 本地 mock 的 `API_PREFIX` 同步由 `/csas/api/v2` 改为 `/api/v2`
> （`RELEASE_ROUTE` 由常量派生），`test_client.py` 三处 `_point_at`
> 与 tier 期望值同步，路径描述四处同步。**`/csas` 是 dev/prod 真实
> 部署主机的前缀，不属于冻结的 `api/v2/releases/check` 路径段**（§0
> 前置事实 2、§2 表 prod/dev 行、requirements 冻结契约原文均不改）；
> 镜像根取 base 的 origin，本改动对其零影响。§2 表 local 行
> `http://127.0.0.1:7778/csas` 为修订十八前快照，按 R10 不改写，
> 现行值以本条与 verification.md「local tier 去 /csas」为准。
> 他人批次文档（`batches/mock/`、`batches/devtools/` 考古报告）与
> 只提端口不带路径的引用按 R6 一律不动。零上游文件、R2 清单未变、
> 零登记号、零新增豁免，按 §4.1 不触发重签。本条由 AI 追加、git 留痕。
> 2026-11-12（十九）Peer Review 推荐方案 A 处置（责任人粘贴裁决报告
> 并授权「按推荐帮我修改吧」）：评审基线 `d764f4d5..951f8884`（4 提交、
> 28 文件 +3975/-8），finding-A/B/C/D 与 design 措辞差经只读复核成立。
> ① **finding-A**：`test_runner.py` 三处 `skipif(WIN32)` 的 reason 原称
> 「Windows twin runs on Windows CI」，与实施态不符——Windows CI 只跑
> `test_windows_wrapper_shape` 命令串断言，POSIX 三条 `file://` e2e 并无
> Windows 同构孪生；改为如实措辞（POSIX e2e 需要 sh、Windows CI 仅断言
> 命令串、真实 console e2e 属手工冒烟 8）。R13 豁免条目数不变。
> ② **finding-C**：`commands.py::mirror_root()` docstring 原称 base 不可
> 解析时「flow 判定更新命令不可用」；实际 flow 无此检查，
> `install_script_url()` 退化为相对 `/install.sh|/install.ps1`，由 wrapper
> 下载失败分支计数并停止兜底。改为如实描述（§3.4/§3.6）。
> ③ **finding-B**：Windows wrapper 的 `IRM | IEX` + catch 失败计数依赖
> 镜像安装脚本以 `throw` 报错；若脚本改 `exit 1`，`IEX` 内直接终止
> powershell 进程、绕过 catch，计数与停止提示同时丢失。该约定此前只隐含
> 在 `aixcoding/release/install-internal-mirror.ps1`（实测全部失败路径
> 均为 `throw`、无裸 `exit 1`），现于 `build_windows_wrapper()` docstring
> 显式锚定。注释级变更，不改命令串、不新增豁免。
> ④ **finding-D**：`tmp=$(mktemp) || exit 1` 不追加失败计数——按评审建议
> **驳回修复必要性**，仅留记录：该路径是宿主无可用临时目录时的极端兜底，
> 不进入安装/重启，计入 D2「连续失败」反而可能误触发 skip-today。代码零
> 改动。
> ⑤ 已签认正文六处历史快照措辞差，按 R10 **原行不改写**，现行口径统一
> 以本条为准：
> - §3.3:282 文案「msg() 借壳 key + en fallback + zh-Hans po」→ 实为
>   `login.py` 同构纯中文常量（修订六/十七）；
> - §3.3:280/:293 构造参数 `on_confirm: Callable[[], None]` 与「按钮动作
>   经 on_confirm 回调」→ 实为 `on_result: Callable[[str], None]`，
>   `flow._ask` 用 future + `deliver`，答案只由按钮交付、不靠 dismiss；
>   `_before_dismiss` 的 `None → LATER` 兜底在严格模态下不可达；
> - §3.3:285-286、§9 假设表首行、§13 验收第 5 条的「普通版 Esc/点击
>   外部＝下次提醒」「强更框可被 Esc 逃逸」→ 两种弹框统一严格模态
>   （修订十七）；
> - §2:210 与 §3.6:361 的「tier 表归 commands.py」→ `_TIER_BASES` 实
>   位于 `service/aixcoding/update/client.py`，`commands.py` 仅承担镜像根
>   派生；local 现行值见修订十八；
> - §12:490 回滚「上游 1 处接线行（C172）+ locales 生成条目随 i18n
>   流水线刷新」→ locales 已于修订六取消、不再生成；
> - §3.4:308-312「两平台绝不使用管道」→ 仅 POSIX 为先下载后执行；
>   Windows 仍为 `IRM | IEX` 管道，靠 `-ErrorAction Stop` 挂在下载本体
>   与安装脚本 `throw` 约定保证 catch 计数（见本条③）。
> ⑥ **§12 回滚现行 R2 清单**（三个上游文件，行数与登记号均未变）：
> `src/chrys/app/tui/app.py`（+4，C172）、
> `tests/architecture/trajectory_wait_manifest.json`（守卫生成产物、JSON
> 免 marker）、`pyproject.toml`（+3，C173 目录级 RUF001/S603 豁免）；
> revert 批次 PR 即净，其余全部为 aixcoding 树内新增，用户侧
> `aixcoding-update.json` 残留无害。
> ⑦ R13 就地注释：本轮仅改 `src/chrys/app/aixcoding/update/` 内两处
> docstring 与测试 reason，无新中文常量、无新 `subprocess` 调用，
> `pyproject.toml` 的 C173 就地注释与豁免条目数零改动。
> ⑧ 评审 HOWTO ②「换 AI 交叉」为 Q1 建议非强制；本次同源 AI 独立性弱，
> 是否补异源交叉由责任人裁决，推荐方案 A 不补。
> 零上游文件、R2 清单（3 个上游文件及各自行数）未变、零登记号、
> 零新增豁免，按 DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任人
> 2026-11-12 本人落盘值。本条由 AI 追加、git 留痕，证据见
> verification.md「Peer Review 推荐方案 A 修复」。
> 2026-11-19（二十）内网实测修复（责任人现场裁决，AI 实施，fix 分支
> `fix/auto-update-restart`，基线 31c9cfdc；同两提交曾落旧分支
> `fix/aixcoding-auto-update-restart`（责任人 2026-11-19 裁决：旧分支由
> 其自行处理，本批不动），追溯以本条为准）：
> ① **镜像根临时写死生产 origin**
> （不分环境）——dev 网关未发布裸 origin 的文件镜像路径，D4 推导地址在
> dev 环境始终 400；dev 镜像发布后恢复推导。② **重启改裸命令名**——离线
> 包入口脚本 shebang 指向构建机 mktemp 解释器，绝对路径 exec 报 ENOENT
> （首次真实更新发现），PATH 可解析时用 `aixcoding-cli` 重启。③ **重启
> 不再占用当前终端**（责任人内网实测截图裁决）：原 exec 方式使新 TUI 与
> 用户 shell 输出交错；改为 wrapper 在**新终端窗口**启动——Linux 走
> x-terminal-emulator/gnome-terminal/konsole/xterm 链、macOS 走 osascript
> Terminal do script、Windows 走 Start-Process 新控制台；无窗口环境
> （SSH/headless）打印手动启动提示后退出。更新在重启前已完成，三分支均
> 不改更新成败语义。§3.4 的「exec 重启」措辞以本条为准；shebang 根治
> （build_offline_dist 入口脚本改写）经责任人裁决本轮不做。
> 本条后续处置（同日评审轮，AI 实施）：④ **pin 的已知副作用**——期间 dev
> 环境检查走 dev 网关、安装装的是生产制品（跨环境混装），dev 镜像发布恢复
> 推导后消除（**责任人 2026-11-19 确认可接受**）；**Linux 启动分支补显示
> 环境判定**（DISPLAY/WAYLAND_DISPLAY），
> 使「无窗口环境打印手动启动提示」的承诺成立；「无窗口环境」提示降级为
> relaunch_argv 返回 None 时的唯一出路（不再执行注定失败的 argv0 回退）；
> Windows 重启移出 try 块（重启失败不计失败 tally，与 POSIX 对齐）；
> osascript 参数改 shlex.quote 传递（session_id 含单引号亦安全）。
> 2026-12-03（二十一）**更新流程整体改造**（责任人 2026-12-03 连续三条消息
> 定稿，原文：「1、升级流程改造 新流程：检查是否更新接口……下载地址进行新
> 安装包的下载，下载完成后弹窗提示退出当前应用然后开始安装……安装完成后帮
> 我自动打开。2）之前每天只会请求一次后端……现在需要每次都检查，然后对应
> 其它的跳过本版本的更新，还有稍后更新的逻辑不变」；追认口径：「应该是点击
> 立即更新后，然后进入下载过程，下好了之后弹窗确认退出当前软件并安装，只有
> 这一条安装路径，其余情况维持现状」；第二弹窗「这里只有确认」）：
>
> ① **单一安装路径**：检查 manifest 的 `artifact.url` 即安装包直链——flow
> 后台下载到 `<config_dir>/updates/<version>/`（包名取 URL basename），下载
> 完成后弹**就绪弹窗**（"新版本已就绪，退出当前应用并安装？"，**仅一个
> "退出并安装"按钮**，复用强更单按钮 + 严格模态 + Esc 吞掉手法，修订十七）
> → 确认 → wrapper 从**本地包**安装（解压到临时目录 → 运行包内
> `./aixcoding-cli install`）→ 成功后按修订二十的新终端窗口重启。**旧
> "更新指令下载镜像 install.sh/ps1"通道整体退役**：`commands.py`
> （mirror_root/install_script_url/_PINNED_MIRROR_ORIGIN）删除——修订二十①
> 的 pin 问题随之天然消失（artifact.url 来自应答检查的同一服务端，天然
> per-environment）；`aixcoding/release/install-internal-mirror.*` 保留
> 初装用途，仅不再承担更新指令角色。§1.1 R-需求③、§3.4 的 install_url
> 管道措辞、§3.6 全节均被本条取代（R10 原行不改写）。
>
> ② **检查频率改每次启动**：删除 24h 间隔闸（`CHECK_INTERVAL_SECONDS`
> 退役），每次启动都真实调检测接口；`checked_at` 仍随 state 写入（仅观测，
> 不再参与任何闸）。失败计数 D2、skip-today、skipped_version、缓存重显
> （§3.2 末段）语义**维持现状**——§3.2 checked_at 行与 §3.5 第 4 步的
> 「超 24h → 检测」措辞被本条取代。
>
> ③ **下载编排**：后台 daemon 线程承载（对齐既有 `_fetch_in_background`
> 手法，httpx `trust_env=False` 同构）；下载开始/完成/失败以 TUI 通知
> （notify toast）呈现，v1 不做交互式进度框；manifest `artifact.sha256`
> 可选字段 → `AppUpdate.sha256`，下载后本地校验，不匹配则删包 + 通知
> 失败（不计入 D2 失败计数——网络/文件失败不是安装失败）。下载失败 =
> 通知 + 清理残包，不弹框不计数，下次启动重试。
>
> ④ **同版本包复用**：`<config_dir>/updates/<version>/` 下已有该版本的
> 完整包（下载完成且 sha256 校验通过时落 `package.json` 元数据标记）→
> 用户点"立即更新"时跳过下载直接进就绪弹窗；就绪弹窗为确认即装、无取消
> 按钮且流程不可逆（TUI 随即退出），故**不持久化任何"就绪待确认"状态**——
> 用户若在就绪弹窗弹出前退出程序，下次启动按第一弹窗重来（包仍在，
> "立即更新"秒进就绪弹窗）。
>
> ⑤ **wrapper 本地包安装**（取代 §3.4 的 install_url 形态）：输入
> `package_path` + `expected_sha256`（可选，wrapper 侧复验）+ 修订二十的
> 新窗口重启与 D2 计数机制不变。POSIX：等父进程退出 → mktemp 解包
> （tar.gz/zip 均支持）→ 包内 `./aixcoding-cli` 存在性检查 → 运行
> `./aixcoding-cli install` → 新窗口重启；Windows：Expand-Archive →
> `.\aixcoding-cli.exe install` → Start-Process。失败仍＝追加 tally +
> 打印错误 + 停止（R-需求④）。
>
> ⑥ **本地调试逃生门**：`AIXCODING_UPDATE_FAKE_INSTALL=1` 时 wrapper 跳过
> 解包/安装，写 `<config_dir>/update-fake-install-ok` 标记文件（含版本）
> 后照常重启——保护开发机 `~/.local/bin` 真实安装，其余链路（下载 →
> 就绪弹窗 → 退出 → wrapper → 新窗口重启）全真。mock 服务器配套：
> `artifact_url` 运行时旋钮 + 静态假包路由（生成的含 `aixcoding-cli`
> 假入口的 tar.gz/zip）。
>
> R2 清单（3 个上游文件及各自行数）未变、零登记号、零新增豁免（update
> 目录级 RUF001/S603 已覆盖新代码），按 DEVELOPMENT §4.1 不触发重签，
> 头部签认字段保持责任人 2026-11-12 本人落盘值。本条由 AI 追加、git
> 留痕；新增网络等待按守卫要求随批刷新
> `tests/architecture/trajectory_wait_manifest.json`（§4 第 2 行机制不变）。
> 2026-12-04（二十二）**Windows「驱动器不存在」现场问题处置**（责任人
> 2026-12-04 提交问题记录并裁决「可以」按建议修复；AI 先行核查确认
> D1-D4 仍存在、D5 已随修订二十一并消除，§2 判定链整体消失）。按
> 问题记录 §7 建议实施：
>
> ① **记账健壮化**：Windows catch 内 tally 行与 fake-install 分支的
> marker 行改 `Add-Content -LiteralPath … -ErrorAction SilentlyContinue`
> 并整体包 `try { } catch { }`——记账/marker 失败绝不掩盖安装失败；
> POSIX fail 行追加 `2>/dev/null || true` 同思路。
>
> ② **通配符面收口**：`Expand-Archive` 与 `Get-FileHash` 的包路径改
> `-LiteralPath`（`-Path` 对 `[]` 有字符集语义；SemVer 版本号不含，
> 属预防性收口）。
>
> ③ **Windows fallback 目录用安装目录形态**：`_launcher_fallback_dirs()`
> 分平台——Windows 查 `%LOCALAPPDATA%\chrys\bin`（候选名依次
> `aixcoding-cli.exe`、`chrys.exe`），POSIX 保持 `~/.local/bin`、
> `/usr/local/bin`（`\usr\local\bin` 无盘符死条目随之消失）。
>
> ④ **relaunch 目标校验与回退**：`_windows_relaunch_snippet()` 先判
> 目标可用——含路径分隔符走 `[IO.File]::Exists()`（对失效盘返回 False
> 而非抛 DriveNotFound），裸命令名走
> `Get-Command -CommandType Application -ErrorAction SilentlyContinue`
> → 可用才 `Start-Process`，否则打 `_MANUAL_RELAUNCH_HINT`；拒绝把
> 已失效的绝对路径交给 Start-Process。
>
> ⑤ **Windows 安装目录优先于 PATH**：`relaunch_argv()` 在 win32 上
> 先探测 fallback（安装目录）目录，PATH 命中次之——残留 PATH 旧条目
> （映射盘/可移动盘）不再胜出；POSIX 顺序不变（PATH 命中通常即安装器
> 的规范位置）。
>
> 问题记录的 §6 现场信息因旧版已被新流程替换而无法按原样采集，改按其
> §8 用新 wrapper 复现验收；`config_dir` 本身落在失效盘属环境因素，
> 客户端仅按 ① 把它变安静。零上游文件、R2 清单未变、零登记号、
> 零新增豁免；按 DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任
> 人 2026-11-12 本人落盘值。本条由 AI 追加、git 留痕。
> 2026-12-04（二十三）**评审意见处置（P1-P6）**（责任人 2026-12-04
> 提交评审报告，AI 按报告建议逐条处置）：
>
> ① **P1（必改·回归）**：修订二十一新增的 manifest `artifact.sha256`
> 未同步冻结 mock 契约的 `aixcoding/tests/mock/test_update_server.py`
> ——两处集合断言红。改为含 `sha256` 的集合并断言等于
> `fake_package_digest()`；另补两条专项（外域 `download_url` 不带
> `sha256`——钉住 `effective_artifact_sha256` 的空摘要分支；
> `artifact_sha256` 旋钮覆盖真摘要）。验收门禁清单补入
> `aixcoding/tests/mock`（verification.md 两轮清单遗漏是该红项漏网
> 的直接原因）。
>
> ② **P2（高危·安全）**：应答 `version` 未校验即拼进
> `<config_dir>/updates/<version>/`，绝对路径可令 pathlib 丢弃前缀，
> 叠加 `mkdir(parents)` 与 `_drop_package` 的删目录形成界外写/删。
> `_parse_response` 现对 `version` 复用 `_is_strict_semver`（与请求侧
> 及 mock 同严格度），并新增 `_is_http_url` 限制 `artifact.url` 为
> 绝对 http(s)（产物会被执行，其余 scheme 一律拒绝）；不合法应答按
> 解析失败静默跳过（fail-safe 语义不变）。`test_client.py` 补三条
> 脏应答用例（绝对路径 version、穿越 version、file:// url）。
>
> ③ **P3（风险裁决，留痕）**：`artifact.sha256` 仍为可选字段——真实
> 后端若不下发，首个真实更新将是「明文 HTTP 下载且零完整性校验后执行
> 二进制」。评审建议升级为后端硬性要求；责任人裁决前客户端维持现状
> （fail-safe 不阻断更新），风险登记于此并在 manual-testing.md 联调
> 确认点保留。**待责任人裁决**：要求后端补 `sha256`，或显式接受残余
> 风险。
>
> ④ **P4（低）**：fake-install 分支 `mkdir -p $(dirname …)` 补引号
> （路径含空格时逃生门失效）。
>
> ⑤ **P5（低）**：摘要复验挪到解包之前（POSIX：先 hash 再 case 解包；
> Windows：先 Get-FileHash 再 Expand-Archive）——篡改包不再白解压，
> 失败退出更早。
>
> ⑥ **P6（低·一致性）**：三处无括号 `except A, B:`（client/flow/mock
> server）统一为括号写法（PEP 758 语法合法但风格不一致）。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；P3 未决不影响本次
> 处置不触发重签（DEVELOPMENT §4.1）。本条由 AI 追加、git 留痕。
> 2026-12-04（二十四）**`artifact.sha256` 支持整体退役**（责任人裁决：
> 「这个接口没看到返回，去掉吧」——真实后端 200 应答的 `artifact` 只有
> `platform/architecture/url`，不下发摘要；P3 以示险关闭）。实施：
>
> ① **client**：`AppUpdate` 删除 `sha256` 字段与 `artifact.sha256` 解析；
> 应答 `version` 的严格 SemVer 校验与 `artifact.url` 的 http(s) 限定
> （修订二十三②，P2）**保留**——那是路径注入防线，与摘要无关。
>
> ② **flow**：删除下载后摘要校验分支、`_sha256_matches`、`_drop_package`
> （唯一调用方即校验失败分支）与 `_VERIFY_FAILED_NOTICE`；包复用判定
> 退化为「元数据版本匹配 + 文件仍存在」；`package.json` 不再记 `sha256`。
>
> ③ **runner**：`build_*_wrapper` / `build_wrapper` / `start_update_and_exit`
> 删除 `expected_sha256` 参数与两平台复验块；本地包安装、`-LiteralPath`、
> 记账健壮化（修订二十二）、重启校验与回退（修订二十二③④⑤）全部
> 保持。
>
> ④ **mock**：manifest 不再携带 `artifact.sha256`，`artifact_sha256`
> 运行时旋钮与 `fake_package_digest()` 删除（遗迹清理，mock 回到与真实
> 契约一致的空摘要形态）；假包路由保留（下载链路仍可本地演练）。
>
> ⑤ **测试**：client/flow/runner/mock 四处摘要用例删除或改为「无摘要
> 步骤」断言；P2 脏应答三条、P4/P5（P5 随摘要删除而失效）、修订二十二
> 全部用例保留。验收：auto_update + mock 174 passed, 2 skipped；本地
> 全链路演示实跑通过（检查 → 下载 → 本地包安装 → 重启）。
>
> **残余风险（明示接受）**：更新包无内容完整性校验，检查与下载均为
> 明文 HTTP；首个真实更新等于「执行明文下载的二进制」。责任人已知情
> 并裁决去掉，风险登记于此，后续如后端补摘要另起修订恢复。
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由
> AI 追加、git 留痕。
> 2026-12-04（二十五）**第二轮评审 N1/N2 处置**（评审结论：P1-P6 全部
> 闭环、可直接提交；N1/N2 低优先级，本次顺手关闭）：
>
> ① **N1（UX 一致性）**：缓存回退路径（新检查失败 → 缓存判定仍有新版本）
> 构造的 `AppUpdate` 恒无下载地址，用户点「立即更新」后原先只写一条
> detail 日志便静默结束（强更单按钮场景尤其费解）。`_confirm_update` 在
> 「无 URL 且无已下载包」分支改为 `_notify` 新文案「暂时无法获取更新包，
> 本次不更新，将在下次启动时重试。」（与下载失败文案区分：那是下载
> 出错，这是根本没有可下载地址）；`test_flow.py` 补
> `test_cached_fallback_confirm_without_a_package_notifies` 钉住
> 「展示 → 确认 → 有通知 → 不下载 → 不进就绪框 → 不启动安装」。
>
> ② **N2（文件名碰撞）**：`_safe_url_basename` 的保留名单加入
> `package.json`（与 `.`/`..` 并列）——URL basename 恰为元数据文件名时，
> 包文件会被 `_write_package_meta` 覆盖、复用路径再把 JSON 当包解压失败
> 并计入 D2 tally。改后此类 URL 退化为固定名 `aixcoding-update-package`，
> 包与元数据互不侵占；`test_flow.py` 补保留名单元用例。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由
> AI 追加、git 留痕。
> 2026-12-06（二十六）**安装输出不再污染旧终端**（责任人现场反馈：更新后
> 新窗口开了新版，但旧控制台停在 install 输出 + GTK 警告后、看似未结束）。
> 根因不是 install 脚本：wrapper 的 stdout/stderr 继承旧终端（修订廿一的有意
> 设计），install 输出与新终端模拟器的 GTK/AT-SPI 启动警告都顺着这条继承链
> 打进已回到提示符的 shell——shell 不会为 detached 子进程重打提示符。实施：
>
> ① **runner 日志**：新增 `install_log_path(config_dir, version)` ＝
> `<config_dir>/updates/<version>/install.log`（与包同目录、稳定可查）。
> `build_posix_wrapper` 把 install 的 stdout/stderr 收到该日志（`>{log} 2>&1`），
> 成功静默、失败把日志 `cat` 回 stderr 并打印日志路径；`build_windows_wrapper`
> 用 `*>` 收全部流，catch 里 `Get-Content` 回显 + 打印路径。日志写入失败不影响
> install 判定与 D2 计数（best-effort，`|| true` / try-catch）。
>
> ② **GTK 警告**：`_posix_relaunch_snippet` 四个 Linux 终端模拟器启动命令与
> macOS osascript 启动命令补 `>/dev/null 2>&1`——只静音启动器自身的噪音，
> 新窗口里 TUI 的终端不受影响；无窗口路径的手工提示仍走 stderr。
>
> ③ **不动的部分**：`spawn_wrapper` 的 fd 继承保持（失败回显要靠它抵达旧
> 终端）；install 命令本身、D2 计数、重放与回退逻辑、修订廿二全部处置不变。
>
> ④ **测试**：`test_runner.py` 的 `_build` / windows shape 传入新参数；新增
> 成功时日志落盘断言、失败回显专项用例（捕获 stderr 验证日志内容与路径
> 提示）、shape 断言重定向与四分支静音；`sh -n` 语法回归保持。
>
> **残留说明**：旧终端仍不会由程序主动关闭（那是用户自己的 shell，设计上
> 不接管）；按回车即可回到干净提示符。零上游文件、R2 清单未变、零登记号、
> 零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-06（二十七）**第三轮评审（wrapper 输出治理）后续处置**（评审清单 1-9）：
>
> ① **Windows 回显二次包装修订 1**：catch 里 `Get-Content | Write-Error` 改为
> `Get-Content | ForEach-Object { [Console]::Error.WriteLine($_) }`——逐行原样写出，
> 不带 `Write-Error:` 记录包装与调用位置，且不受 `$ErrorActionPreference` 影响。
> 失败摘要也由 `Write-Error` 改为 `[Console]::Error.WriteLine`。
>
> ② **解压警告不再误判 2**：POSIX 的 `unzip` / `tar` 返回 1 表示"有警告但已解出"，
> 原 `|| ok=0` 会把包已解开的情况判为失败并计入 D2。现改为只在解压器缺失
> （`command -v` 失败）时 `ok=0`，返回非 0 只往日志记一行，最终以
> `[ -f "$work/aixcoding-cli" ]` 为判据。Windows 侧 `Expand-Archive` 仍 `-ErrorAction
> Stop`（无 warning 退出码语义）。
>
> ③ **Windows 支持 tar 包**：owner 确认线上包 zip / tar 均可能。Windows 10+ 自带
> `tar.exe`，`build_windows_wrapper` 按包路径后缀分派：`.zip` 走 `Expand-Archive`，
> 其余走 `tar -xzf`；tar 的非 0 退出同样只记日志，以 `Test-Path` 的 exe 为判据。
>
> ④ **日志策略统一 4**：wrapper 启动时 `: > log`（POSIX）/ `Set-Content`（Windows）
> 截断一次，之后解压 stderr 与 install 输出统一 `>>` / `>>*` 追加——解压告警不再
> 被安装阶段冲掉，重试也从干净日志开始。
>
> ⑤ **失败输出顺序 5**：统一为 失败句 → 日志内容 → 日志路径 → 提示符提示。
> `_FAILURE_MESSAGE` 相应从 "see the output above" 改为 "see the output below"。
>
> ⑥ **第 3 项（version 校验）不重复修**：复核发现 `client.py:_parse_response` 已做
> `_is_strict_semver(version)` + `_is_http_url(download_url)` 双重校验（修订二十三），
> 缓存回退的 `state.latest` 亦源自同一出口（`flow.py:276-282`），链路闭合；评审清单
> 里"只校验非空字符串"是修订前基线。
>
> ⑦ **测试**：新增解压返回 1 容错 e2e（纯 shell tar 桩，避开真 tar 的沙箱警告）、
> Windows tar 分派 shape、失败回显顺序断言；POSIX shape 的 `script.count("cat ")`
> 子串计数改为断言具体片段。
>
> **后续未处理（低优先级，评审 6-9）**：启动器静默失败的联调判据与日志路径已补入
> `manual-testing.md` §6；`updates/` 按版本累积不清理（8）暂缓——需先定义保留策略与
> 与 D2 计数目录的隔离，避免误删正在用的包。
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-06（二十八）**Windows 包格式契约冻结（方案 A）**。owner 提出
> "不能保证每台 Windows 环境一致"——根因是 wrapper 依赖宿主工具，探测分支只会越堆越脆。
> 发布侧本就有平台↔格式契约（`install-internal-mirror.ps1:55` 硬编码 Windows zip、
> `INSTALL.md:52` "Windows ZIP 离线安装包"），故把不确定性从 wrapper 拿掉：
>
> ① **撤销修订二十七③**：Windows 不再按后缀尝试 `tar -xzf` / `tar.exe`，只走
> `Expand-Archive`（PowerShell 5.0+ 内置，Windows 10+ 随系统保证）。`artifact.url`
> 非 `.zip` 时直接 `throw` "包格式与平台不符：Windows 仅支持 .zip 离线包；
> 收到 …；请核对 artifact.url"，不再做环境探测。
>
> ② **日志编码单一来源**：去掉 `Set-Content -LiteralPath log -Value ''` 预写
> （PS 5.1 写 UTF-16LE、PS 7 写 UTF-8，与 `>>*` 的控制台编码可能不一致），改为
> `Remove-Item -LiteralPath log` 删旧日志；文件由首次 `>>*` 写入时按当前 PowerShell
> 自身编码创建，全程一致，重试从空日志开始。
>
> ③ **异常原因不再被吞**：catch 在失败句后增加
> `[Console]::Error.WriteLine($_.Exception.Message)`。契约违规发生在 install 之前，
> 日志为空/不存在，否则用户只看到通用失败句看不到原因。
>
> ④ **POSIX 不改**：`tar` 是 POSIX 强制项、`unzip` 分支是超集，保留 zip/tar 双支持。
>
> ⑤ **测试**：删 Windows tar 分派用例，改为契约外格式明确报错断言；shape 断言
> `Remove-Item` 且无 `Set-Content`、异常消息回显。
>
> ⑥ **待实机确认收窄为一项**：Windows 只需确认 `.zip` 包内根目录直接含
> `aixcoding-cli.exe`；不再需要确认 `tar.exe` 是否存在、也不再有 PS 5.1/7 编码混用。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-06（二十九）**递归查找包内可执行文件**。owner 问"能支持递归找一下吗"——
> 把修订二十八⑥的最后一项实机确认也消掉：包内 `aixcoding-cli(.exe)` 无论直接在
> 根目录还是套一层 `dist/`，wrapper 都能找到。
>
> ① **POSIX**：`exe=$(find "$work" -type f -name aixcoding-cli -print 2>>log | head -n 1)`，
> `find` 是 POSIX 强制工具（无新依赖），`head -n 1` 取首个匹配（避开非 POSIX 的
> `-quit`）；`chmod` 与 `cd "$(dirname "$exe")"` 都基于实际找到的路径。
>
> ② **Windows**：`Get-ChildItem -LiteralPath $work -Recurse -Filter 'aixcoding-cli.exe'
> -File -ErrorAction SilentlyContinue | Select-Object -First 1`，PowerShell 3.0+ 内置
> （无新依赖）；`Push-Location (Split-Path -Parent $exe.FullName)` 在 exe 所在目录执行。
>
> ③ 找不到时仍走原有 `throw` / `fail` 路径（tally + 失败回显 + 日志路径），语义不变。
>
> ④ **测试**：`_make_fake_package(nested=True)` 造 `dist/aixcoding-cli` 包，新增 e2e
> 验证嵌套包安装成功；两平台 shape 加递归查找与 exe 目录执行断言。实机确认项归零。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-06（三十）**第四轮复审处置（8 项，1 必修 + 2 建议 + 5 低）**：
>
> ① **必修：失败路径泄漏临时目录**。`fail` 现以
> `[ -n "$work" ] && rm -rf "$work" 2>/dev/null || true;` 开头——所有失败分支
> （含 install 失败）先清理再 `exit 1`；原尾部独立 `rm -rf "$work"` 不可达，已删除。
> 新增 e2e 断言失败后 `$TMPDIR` 无 `aixcoding-update.*` 残留。
>
> ② **建议：根目录优先**。`exe="$work/aixcoding-cli"` / `$exe = Join-Path $work
> 'aixcoding-cli.exe'` 先判根目录，未命中才递归——`find` / `Get-ChildItem` 的遍历
> 顺序随文件系统而异，包内多同名文件时不能交给它裁决。
>
> ③ **建议：更正二十六①的日志语义**。原文"日志写入失败不影响 install 判定与
> D2 计数（best-effort）"表述不准确。统一为：**install 日志写入失败即安装失败**
> （POSIX `: > log || fail`；Windows install 前 `[IO.File]::Open` 可写探测，避免
> `>>*` 静默吞输出而 `$LASTEXITCODE` 仍为 0 的假成功）；**只有 D2 tally 写入是
> best-effort**（`|| true` / try-catch）。两平台语义一致。
>
> ④ **低：zip e2e**。线上包为 zip，新增 `test_wrapper_installs_zip_package`
> （`zipfile` 构造 + 真跑 wrapper），补上此前只有 tar.gz e2e 的缺口。
>
> ⑤ **低：失败文案中文化**。`_FAILURE_MESSAGE` 改 `更新失败——输出见下方。`
>
> ⑥ **低：手册判据**。`ps aux | grep aixcoding-cli` → `pgrep -f aixcoding-cli`。
>
> ⑦ **低：fail 回放早期残留日志**（未修，登记为已知边界）。早期失败（mktemp /
> mkdir / 截断本身失败）时本次日志尚未建立，`fail` 仍可能 `cat` 到上一版本残留；
> 概率极低且修复需在日志生命周期引入阶段标记，收益不抵复杂度。install 阶段失败
> 无此问题——日志已在启动截断。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-06（三十一）**终审建议随本次提交**（无必修项，4 建议 + 1 风险提示）：
>
> ① **日志路径 resolve**（终审 1）：`install_log_path` 返回
> `(config_dir / "updates" / version / "install.log").resolve()`。核实生产链路
> `config_dir = get_platform().config_dir = real_path(...)` 已是绝对路径——前提
> 不成立，但零成本防御：避免未来相对路径调用方在 install 的 `cd` 之后把日志
> 写进临时解压目录并被清理。
>
> ② **手册退役内容**（终审 2）：`manual-testing.md §4.3` 标注作废——原文是
> mirror `install.sh` + `exec` 旧通道与旧失败文案（修订 21 / 修订 30 已替换），
> 改为指向现行链路与 §6 排障；同源残留一并清理——§3.1 原称"`artifact.url` 是
> 死字段"与本次改造核心直接矛盾，已改为下载地址说明；§3.2/§3.3 标注作废，
> §2 mirror pin 的"已知症状"改为退役说明；§6 mirror 400 条目同步改写。
>
> ③ **Windows 冒烟项**（终审 3）：manual-testing §6 新增"安装日志不可写"判据
> （把 updates\<version> 置只读），CI 只做字符串断言不覆盖该分支。
>
> ④ **异常原因保留**（终审 4）：`throw ('安装日志不可写：' + $_.Exception.Message)`，
> 回显保留真实 IO 原因。
>
> ⑤ **zip-slip 风险登记**（终审风险提示）：§11 风险表加第 8 行——解压返回 1
> 容错与无摘要校验叠加，恶意 zip-slip 条目可能被跳过后继续执行；对策依赖
> 发布通道可信，完整性需先恢复 `artifact.sha256` 契约。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-07（三十二）**失败闸整体退役 + 每次检查都有可见日志 + 跳出版本在
> 新鲜应答上生效**（owner 裁决：①移除"连续失败就不检查"；②每次请求都要能看到
> 请求日志；③拿到检查结果后先比对是否跳过当前版本，跳过则不弹、否则弹框）。
>
> ① **D2 失败闸退役**：`state.py` 删除 `FAILURES_FILE_NAME` /
> `SKIP_TODAY_FILE_NAME` / `FAILURES_THRESHOLD` 与 `failures_path` /
> `skip_today_path` / `read_failure_tally` / `drop_failure_tally` /
> `skip_today_active` / `create_skip_today` / `drop_skip_today` / `is_today` /
> `_local_date`；`flow.py` 删除两道闸与 `_SKIP_NOTICE` / `_notify_skipped`；
> `runner.py` 两个 wrapper 去掉 `failures` 入参与 tally 追加（POSIX
> `date +%s >> …`、Windows `Add-Content -LiteralPath …`）。**语义**：安装失败
> 仍然打印错误、不自动重启（R-需求④ 不变），但不再影响下一次启动的检查；
> 失败也不再有任何计数落盘。§3.2「双临时文件」、§3.4 失败计数段、§3.5 第 2 步、
> §11 风险 1、§1.2 D2 裁决行、§7 `test_flow.py` 行被本条取代（原行不改写）。
>
> ② **每次检查都有可见日志**（跨批：logging-coverage 口径放宽）：`client.py`
> 每次检查在 `aixcoding.update` 主通道**必有**一条 INFO——
> `更新检查请求：GET <完整 URL（含四参数）>`（发送前即打，超时/断连也有）；
> 结果行只覆盖 200 / 204 / 304：`更新检查响应：HTTP <status>，候选版本 <v>（当前 <v>）`
> 或 `HTTP <status>（服务端无更新）`；**失败分支（网络异常 / 400 / 500 / garbage）
> 只有请求行 + 原 WARNING，没有结果行**。headers 与响应 body 仍只在 detail 卷。
> **面板前提**：F6 Log Viewer 显示 `aixcoding.*` 记录需要 `[logging] panel = true`
> （默认 false）；文件卷 `aixcoding-logs/aixcoding.log` 始终记录，`httpx` 自身的
> INFO 行同样会出现。logging-coverage 批次 design 的"技术细节仅 detail"表述按本条
> 收窄为"每次检查的请求行上主通道，结果行覆盖成功与无更新"。
>
> ③ **统一显示判定（顺带修缺陷）**：`flow.py` 把 `_should_ask(state)` 提前到
> 新鲜检查之后、弹框之前——新鲜应答与缓存回退共用同一条规则（`latest` 非空、
> 不等于运行版本、不等于 `skipped_version`）。修复点：此前**新鲜 200 应答不比对
> `skipped_version`**，服务器持续下发同一版本时每次启动都会重复弹框（与修订九
> "已跳过的不再提醒"相悖）。**`forceUpgrade` 与 `skipped_version` 的优先级：
> force 更高**（责任人更正裁决 2026-12-07，取代同日先前的"skip 优先"口径）——
> 用户在普通弹框点过"跳过此版本"后，服务端把**同一版本**改为 `forceUpgrade`，
> 强更框照旧弹出（仅"立即更新"、Esc/点击外部不可关），`skipped_version` 记录
> 保留但不生效；强更框没有"跳过"按钮，所以不会自我重新武装。理由：被标为强更的
> 恰恰是必须离开的版本，若被跳过压住，最需要升级的那批用户永远看不到提示。
> 运行版本等于 `latest` 时（服务端脏数据）仍然不弹，强更也不例外。
> 实现：`_should_ask` 在 `latest` 判定之后 `if state.force_upgrade: return True`；
> 测试 `test_force_upgrade_overrides_a_skip` + `test_should_ask_rules` 锁定。
>
> ④ **测试**：`test_state.py` 删 D2 用例（保留缓存/跳过）；`test_flow.py` 删
> 5 条闸用例，新增"残留 D2 文件不再拦"、"新鲜应答不重弹已跳版本"、"新鲜应答
> 等于运行版本不弹"；`test_runner.py` 改为断言无 tally；`test_client.py` 新增
> 请求/结果 INFO 断言；logging-coverage 的 204 用例改为"零 WARNING"。
> `manual-testing.md` §2 的失败闸行与 §6 "想立即重试"行同步改写。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；不触发重签。本条由 AI 追加、git 留痕。

> 2026-12-07（三十三）**更新包改为原生安装程序：解压 / 包内 install / 自动重启链路整体退役**。
> 触发事实：真实制品已是平台原生安装包（`.exe` / `.pkg` / `.deb`），包内不再有
> `aixcoding-cli(.exe)` 入口与 `install` 子命令；OS 安装器（Windows UAC、macOS
> Installer.app、Linux 包前端）自己要求安装时无运行中的 Chrys 实例，向导与管理员提示
> 也由 OS 拥有，客户端既看不到安装结果、也无从判断成败。修订二十一的「解压 → 运行包内
> install → 新窗口重启」因此失去全部对象。
>
> ① **runner 重写（§3.4 全节被本条取代）**：
>
> - 新增 `posix_installer_snippet()`（darwin `open <pkg>`、linux `xdg-open <deb>`）与
>   `windows_installer_snippet()`（`Start-Process -FilePath <exe> -ErrorAction Stop`）——
>   "双击安装包"的等价启动；`build_wrapper(parent_pid, config_dir, package_path, version)`
>   按平台选一个交给 wrapper，路径一律 `shlex.quote` / PowerShell 单引号字面量转义。
> - wrapper 顺序：**等父进程退出**（`kill -0` / `Get-Process`，前置事实 7）→
>   `AIXCODING_UPDATE_FAKE_INSTALL=1` 演练分支（写 `<config_dir>/update-fake-install-ok`，
>   含时间戳与版本，打印「假安装：未启动安装程序。」并 `exit 0`）→ 安装包存在性检查 →
>   启动安装器（启动器自身输出重定向丢弃，GTK/dconf 噪声不落到用户刚回来的 shell）→
>   失败打印「无法启动安装程序，请手动双击下方安装包完成安装。」+「安装包：<path>」+
>   条件式提示行后 `exit 1`；缺包打印「安装包不存在（可能已被清理），请重新发起更新。」
>   同一尾缀。`spawn_wrapper` 仍继承 stdout/stderr（失败文本必须抵达旧终端，修订二十六③
>   的理由不变）。
> - 退役：`tar` / `unzip` / `Expand-Archive` 解包、包内 `aixcoding-cli(.exe)` 根目录优先 +
>   递归查找、`aixcoding-cli install` 子进程、`install_log_path()` 与 install 日志截断/回显、
>   `relaunch_argv()` / `_posix_relaunch_snippet()` / `_windows_relaunch_snippet()` /
>   `_launcher_fallback_dirs()` / `_launcher_candidates()` / osascript / 终端模拟器探测、
>   `-s <session>` 会话恢复。修订二十一⑤、修订二十二③④⑤、修订二十五至修订三十一的
>   wrapper 侧机制随之失效（失败 tally 已由修订三十二退役）。
> - `start_update_and_exit(config_dir, exit_app, *, package_path, version="", parent_pid=None)`：
>   **spawn 成功才调用 `exit_app()`**；spawn 失败在主通道记 ERROR
>   「自动更新启动失败：更新助手未能启动，本次不会退出程序。」并返回 `False`，TUI 保持运行。
>   **不回写**：Chrys 不安装、不判成败、不重启；用户在向导结束后自行重开（就绪弹框原文已改，见④）。
> - **交互只有一次确认**：下载完成 → 就绪弹框 → 用户点「退出并安装」= **直接执行安装**
>   （包装器模拟用户双击安装包），此后不再有任何客户端交互，后续（向导、权限、升级/覆盖、
>   旧版本清理、是否需要卸载、重开）**全部交给安装器与用户**。本模块不评估也不处理卸载：
>   客户端看不到安装结果，对"旧版本如何消失"既无信息也无职责。
>
> ② **flow 下载后新增结构性校验**：`_package_problem(path)` 按扩展名比对文件头
> （`.exe`→`MZ`、`.pkg`→`xar!`、`.deb`→`!<arch>\n`、`.rpm`→`\xed\xab\xee\xdb`）+ 最小体积
> 1024 字节；未知扩展名只查体积。`_download_package` 在 `.part` → 正式名的 `replace` **之后**
> 校验，失败写 detail「新版本安装包校验失败：<原因>（url=…）」、`unlink` 该文件并返回 `None`
> ——flow 走既有的下载失败通知（不弹就绪框、不启动安装器）。动机：网关登录页、代理错误页、
> 截断体被保存为 `.exe`/`.pkg`/`.deb` 后会直接交给 OS 安装器，校验必须发生在启动之前。
> **内容完整性校验仍不做**（修订二十四）：真实性交给平台签名（Authenticode / Developer ID /
> dpkg 签名），客户端不自造摘要；复用判定（`package.json` + 文件仍存在）不变，校验只发生在
> 下载路径。
>
> ③ **client 世代标识与 artifact 目标校验**：`_CLIENT_TYPE` 由 `cli` 改为 `cli_v2`——服务端据此
> 区分原生安装包世代与仍需旧归档包的 `cli` 客户端，两代永不同包型。新增
> `_ARTIFACT_PLATFORMS` / `_ARTIFACT_ARCHITECTURES` 别名表（windows/win64/win32、
> macos/darwin/osx；arm64/aarch64、x64/amd64/x86_64）与 `_expected_artifact()` /
> `_artifact_mismatch()`：**只有已知且不符**才拦截（字段缺失或未知值放行），不符时按既有静默
> 失败路径跳过，detail 记「更新检查应答的 artifact 与本机不符：<原因>（artifact=…，body=…）」。
> 理由：错平台/错架构的安装包现在会被直接启动。
>
> ④ **就绪弹框文案**（`_READY_BODY`）：旧文案承诺「退出当前应用并安装……自动打开新窗口」已不符实。
> 改为「新版本已下载完成。确认后将退出当前应用并启动安装程序，请在向导中完成安装（可能提示
> 管理员权限或未知发布者），安装完成后重新打开 AIxCoding。」；标题「新版本已就绪」、单按钮
> 「退出并安装」、严格模态与 Esc 吞掉手法（修订十七）均不变。
>
> ⑤ **mock**：`_ALLOWED_CLIENT_TYPES` 收 `cli_v2`；假安装包按请求平台出 `.exe` / `.pkg` / `.deb`，
> 字节带各自 magic（`MZ` / `xar!` / ar 头）以通过客户端校验；旧 `.zip` / `.tar.gz` 路由保留，
> 供归档形态对比演练。README 同步（`cli_v2` 与假包扩展名）。
>
> ⑥ **测试**：`test_runner.py` 按新契约**整体重写**（OS 启动方式、等待-启动序、缺包与启动失败
> 两条报错路径、fake-install 演练、`start_update_and_exit` 成败分支、"归档机制已消失"反向断言、
> `sh -n` 语法回归），旧文件对 `install_log_path` / `relaunch_argv` 的引用已无法导入；
> `test_dialog.py` 就绪文案断言改新口径；`test_flow.py` 补 `_package_problem` 判定与「校验失败
> 即删包、返回 None」用例，并修正 `_update` seam 去掉 `session_id` 后的记录元组；`test_client.py`
> 补 artifact 平台/架构不符、缺字段放行与 `cli_v2` 断言。验收实跑：
> `aixcoding/tests/auto_update` 85 passed、`aixcoding/tests/mock` 87 passed / 2 skipped；
> Smart Test（本批改动路径）PASSED——tests 13795 passed / 9 skipped、architecture 325 passed；
> `ruff check` / `ruff format --check` 与 `ty check --error-on-warning src/chrys`（darwin/linux/win32）
> 零告警。
>
> ⑦ **被本条取代的正文**（R10 原行不改写，现行口径以本条为准）：
> §1.1 R-需求①（执行深度 c：镜像脚本 → 成功后自动重启）、R-需求③（更新指令＝镜像
> `install.sh`/`install.ps1`）→ 启动本地原生安装包、不重启、不判成败；§2 结构图的
> `runner.py` 行与 `test_runner.py` 行描述；§3.1 末段「`artifact.url` 继续解析但不用于执行」
> → 它现在是唯一安装路径，其 http(s) 限定（修订二十三②）与本条②的文件头校验共同构成
> 启动前的客户端防线；§3.3 的普通/强更文案仍有效，就绪弹框正文以④为准；§3.4 全节；
> §3.5 第 5 步「立即更新 → runner（§3.4）」的实现细节；§10 `test_runner.py` 行；§11 风险 3
> （D3 重启路径失效）与风险 8（解压容错叠加）随解压链路退役而失效，残余风险收敛为
> 「启动的是无摘要校验的外来安装包，真实性依赖平台签名与发布通道」（修订二十四口径）；
> §13 验收第 2 条（夹带 `-s <session>` 的重启序）改为「TUI 退出 → wrapper 等待父进程 →
> 安装器启动 → 用户完成向导后自行重开」，第 3 条「失败不重启」不再适用重启语义、改为
> 「启动失败打印错误与包路径并 `exit 1`」。
>
> 零上游文件、R2 清单（3 个上游文件及各自行数）未变、零登记号、零新增豁免（中文常量仍在
> update 目录级 RUF001 豁免内、`subprocess` 仍在同目录级 S603 豁免内）；按 DEVELOPMENT §4.1
> 不触发重签，头部签认字段保持责任人 2026-11-12 本人落盘值。本条由 AI 追加、git 留痕。

> 2026-12-07（三十四）**后端统一发 zip（安装程序在包内）：客户端先解压再启动 + 评审必修项处置**。
> 触发：后端 200 应答的 `artifact.url` 现在**所有平台都返回 zip**（示例
> `.../releases/cli/0.35.4/release-installers-linux-aarch64-v0.35.4.zip`），平台安装程序
> （`.exe` / `.pkg` / `.deb`）位于 zip 内；修订三十三"下载到的文件就是安装器"的假设不再成立，
> 流程多一步解压。同期评审：1 个必修测试回归、1 个中风险缓存复用缺口。
>
> ① **包形态与校验（flow）**：只接受 `.zip`——扩展名、≥1024 字节、`PK\x03\x04` 文件头，且
> zip 能打开并**至少含一个原生安装程序成员**（`.exe` / `.msi` / `.pkg` / `.deb` / `.rpm`）。
> 修订 32 遗留的缓存（`.tar.gz`，或旧 Windows `.zip` 里只有 `aixcoding-cli.exe`）因此自然被拒
> ——成员名判据显式排除 `aixcoding-cli.exe`。修订三十三②的"按扩展名比单文件头"表
> （`.exe`→`MZ` 等）退役。
>
> ② **解压放在客户端、下载线程内**：`_unpack_installer` 把 zip 解到
> `<config_dir>/updates/<version>/unpacked/`，返回其中最浅路径的安装程序（确定性选择）。
> zip-slip 防线：绝对路径、盘符、`..` 成员、symlink 成员一律拒绝，失败清空 `unpacked/` 并按
> 下载失败处置。解压在下载的 daemon 线程里完成，不占事件循环；**wrapper 仍只做"等父进程退出
> → 模拟双击"**，不引入任何宿主解压工具（`unzip` / `Expand-Archive` / `tar` 依赖归零），
> 修订三十三①的启动语义不变。
>
> ③ **复用同校验**（评审必修项 2）：`_find_ready_package` 每次启动都重跑 `_package_problem`，
> 并核对元数据里的 `installer` 文件仍在；任一失败 = 删除 zip + `package.json` + `unpacked/`
> 后重新下载。`package.json` 新增 `installer` 字段（相对版本目录的路径），`package` 仍记 zip 名。
> 两条后果被堵住：修订 32 上来的旧归档缓存不会被交给 `open`/`xdg-open`/`Start-Process`；
> 修订 34 的 zip 若后续被截断，复用也会发现而非盲启。
>
> ④ **交互不变（责任人口径）**：下载完成 → 就绪弹框 → 用户点「退出并安装」→ 直接启动包内
> 安装程序（模拟双击）→ 后续（向导、权限、升级/覆盖、旧版本清理、重开）全部交给安装器与用户。
> 只是启动目标从 zip 换成解压出的安装程序；失败文案里的"安装包"路径即该安装程序。就绪弹框
> 正文不变（它说的是"启动安装程序"，与包内形态无关）。
>
> ⑤ **评审必修项 1（测试回归）**：`aixcoding/tests/logging_coverage/test_coverage.py` 仍按旧
> 三位置参数调用 `start_update_and_exit("s", tmp_path, …)`，实测 `TypeError`；改为
> `start_update_and_exit(tmp_path, exited.append, package_path=…, version=…)`，整仓回归恢复。
>
> ⑥ **评审低优先项已修**：`_safe_url_basename` 注释改"handed to the unzip step"（归档链路措辞
> 残留）；Windows fake-install 分支补
> `[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName(marker))`——`config_dir` 尚不存在
> 时演练标记也能写入（POSIX 侧原有 `mkdir -p`），shape 断言同补。
>
> ⑦ **评审低优先项记录不改**：`_artifact_mismatch` 对未知 platform/architecture 值放行
> （如 `platform="solaris"`）。按当前裁决可接受——缺字段/未知值是"更老的服务端"的容忍面，
> 已知不符才是错发；若后端下发脏值而 URL 合法，客户端仍会启动，残余风险由发布通道与平台签名
> 承担（与修订二十四一致），本条仅登记。
>
> ⑧ **mock**：默认 URL 改 `release-installers-<platform>-v<version>.zip`，假包用 `zipfile`
> 生成"只含该平台一个安装程序"的 zip（成员带 `MZ` / `xar!` / ar 头，可过客户端解压与校验）；
> 旧 `aixcoding-cli` 的 tar.gz / zip 字节保留供归档形态对比演练；README 同步。
>
> ⑨ **测试**：`test_flow.py` 的下载 / 复用 / 解压 / zip-slip / 校验用例按 zip 语义重写
> （新增"归档缓存被删"、"截断 zip 复用即失效"、"下载后返回解压出的安装程序"、"`..` 成员被拒
> 且不留残迹"）；`test_runner.py` 补 Windows mkdir 断言；`test_update_server.py` 新增"假包是
> ≥1 KiB、内含安装程序的 zip"契约用例（假包用 STORED 而非 deflate——含大量零字节的载荷会被
> 压到客户端下限以下）；`test_dialog.py`、`test_client.py` 不变（文案与 URL 解析不受包形态
> 影响）。实跑：三套合计 **208 passed / 2 skipped**（auto_update 92、mock + logging_coverage
> 116）。
>
> ⑩ **被本条取代的正文**（R10 原行不改写）：修订三十三②（单文件头 + 未限定扩展名）、
> 三十三③④ 的"下载即安装器"前提；§3.4 的启动目标表述改为"启动解压出的安装程序"；§13
> 验收第 2 条在"安装器启动"前增加"zip 先解压"一步。
>
> ⑪ **同日复审补记**（第二轮评审，3 项）：
> ① **mock 默认包过不了客户端校验（必修）**：`_fake_release_zip` 原用 `ZIP_DEFLATED` 压一段
> 4096 个 `\x00`，成品只有 219 字节，被 `_MIN_PACKAGE_BYTES`（1024）拒收——mock 端到端演练
> 走不到解压/启动，与⑧"可过解压与校验"矛盾。改 `ZIP_STORED`（载荷含大量零字节，deflate 的
> 收益是负的），并新增**跨模块契约断言**：`test_flow.py::test_the_mock_release_zip_passes_the_
> client_check` 把 `server._fake_release_zip(...)` 的字节直接喂给 `_package_problem` 断言 None、
> 再走 `_unpack_installer` 断言解出 `.deb`；`test_update_server.py` 另留一条"假包 ≥1 KiB 且内含
> 安装程序"的同侧用例。
> ② **跨平台元数据路径（低）**：`_is_relative_member` 用 `_safe_member_path` 做了反斜杠规范化，
> 但拼接时仍用原始字符串——共享 config dir 时只会"良性未命中"（重下一遍），不是安全问题。
> 现改为**直接用规范化后的成员拼接**，`package.json` 的 `installer` 落盘统一 `as_posix()`；
> 新增反斜杠元数据复用用例钉住。
> ③ **文档重复**：本条末尾"同批其余文档未同步"原重复两遍，已删一条。
>
> 零上游文件、R2 清单未变、零登记号、零新增豁免；按 DEVELOPMENT §4.1 不触发重签。本条由 AI
> 追加、git 留痕。
>
> 零上游文件、R2 清单（3 个上游文件及各自行数）未变、零登记号、零新增豁免（`zipfile`/
> `shutil`/`stat` 均为标准库，中文常量仍在 update 目录级 RUF001 豁免内）；按 DEVELOPMENT
> §4.1 不触发重签，头部签认字段保持责任人 2026-11-12 本人落盘值。本条由 AI 追加、git 留痕。
> **同批其余文档（test-plan / manual-testing / verification / requirements）未随本条同步**，
> 按责任人 2026-12-07 指示本轮只改 design.md。
> 2026-12-09（三十五）**PR #166 独立评审处置（第一批 + B2 判别前置）**。触发：评审裁决
> request changes（B1/B2/B3 + F1–F9）。责任人 2026-12-09 裁决本轮范围：B1 + F1 + F5 + F7 +
> F9 + 文档收尾；B2 先做根因判别再改投递方式（需 Windows 实机验证）；B3 与 F2 待责任人裁决。
>
> ① **B1（必修）检查结果不再把"无更新"与"失败"压成同一个值**：`client.py` 引入
> `CheckOutcome`（CANDIDATE / NO_UPDATE / FAILED / SKIPPED）与 `CheckResult`，
> `_parse_response`、`check_for_update` 一并改返回；`flow.py` 的缓存决策按结果分支 ——
> CANDIDATE 写 `latest`/`force_upgrade`；NO_UPDATE（204/304）覆盖写 `latest=""`、
> `force_upgrade=False`（`skipped_version` 保留，它是版本级记录）；FAILED 保留缓存并继续
> 既有 N1 回退；SKIPPED（查询参数不可构造）不读不写缓存、直接结束。旧行为把 204 当失败，
> 缓存候选（含强更）因此每次启动都弹，点"立即更新"只能得到"暂时无法获取更新包"。
> ② **F1**：`_artifact_mismatch` 改为"已知拼写反查"（`_PLATFORM_OF_SPELLING` /
> `_ARCHITECTURE_OF_SPELLING`），未知 `artifact.platform`/`architecture` 放行 —— 落实修订
> 三十四⑦的裁决；此前白名单式判定把未知值当成"与本机不符"并静默跳过。
> ③ **F5**：`_safe_member_path` 与 `_safe_url_basename` 拒绝 Windows 保留设备名
> （`con`/`prn`/`aux`/`nul`/`com1-9`/`lpt1-9`，大小写与扩展名无关），解压路径继承该拒绝。
> ④ **F7**：复用检查 `_find_ready_package` 移入 `asyncio.to_thread`（zip 校验与淘汰缓存树的
> `rmtree` 不再阻塞事件循环）；下载与解压仍按修订三十四留在下载线程内。
> ⑤ **F9**：`app/aixcoding/update/__init__.py`、`runner.py` 的 fake-install 段、
> `mock/update/server.py` 的假包注释改为现行（修订 33/34）描述，清掉 exit-update-relaunch
> 与归档时代措辞。
> ⑥ **测试**：新增 B1 四条（204 清缓存候选、204 清强更、SKIPPED 不读不清、204 保留
> `skipped_version`）、F1 两条（未知 platform / 未知 architecture 放行）、F5 三条（成员路径、
> URL basename、解压路径拒绝设备名）；`test_client.py` 全部断言改为按 `CheckOutcome` 判定，
> 静默分支用例改名 `test_silent_branches_report_their_outcome`。实跑
> `aixcoding/tests/auto_update + mock + logging_coverage` → **218 passed, 2 skipped**（⑪ 前为 217，+1 条 ASCII 用例）；
> `chrys_test --smart --paths <本批 9 个文件>` → tests 13795 passed / 9 skipped、
> architecture 324 passed；ruff check / format 全绿。
> ⑦ **未闭环（写下时的快照；下文 ⑧⑨⑩ 已逐项关闭，最终只剩 F4/F6/F8——读到本行请继续往下看）**：
> B2（Windows wrapper 用户可见文案，待真机三项判别后改投递
> 方式）；B3（"安装完成后自动打开"撤销还是保留，待责任人裁决原文）；F2（安装形态 gate 口径）；
> F3（明文 HTTP + 零内容校验执行 OS 安装器，需重新示险/ADR 判定）；F4/F6/F8 维持既有登记
> （包内有且仅一个安装程序的契约、`updates/` 清理、就绪弹框无取消）。
> `manual-testing.md` §3.1 的 204 行已同步为"静默并清空缓存候选"。
> 零上游文件、R2 清单未变、零登记号、零新增豁免（`enum.StrEnum` 与 `asyncio.to_thread` 均为
> 标准库）；按 DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任人 2026-11-12 本人落盘值。
> 本条由 AI 追加、git 留痕。
>
> ⑧ **责任人裁决（2026-12-09，评审 B3 / F2 关闭）**：
>
> - **B3 撤销「安装完成后自动打开」**。裁决原文：「现在不需要自动打开，因为流程被阻断，
>   目前没法自动」。性质为**撤销而非延期**——**当前形态不可达**（责任人 2026-12-09 确认）：
>   客户端在安装器启动前已退出，既看不到安装结果，也无从在向导结束后自动重开。据此确认
>   修订三十三①的"用户在向导结束后自行重开"为最终口径——向导归
>   OS 安装器，客户端退出后不轮询、不判成败、不拉起新实例；`requirements.md` 的 2026-12-07
>   补记（重开交给安装器与用户）由此取得裁决依据，不再是 AI 自行判定的需求收窄。
>   `requirements.md` 已追加同文补记，验收口径维持"确认 → 应用退出 → 安装器弹出"。
> - **F2 维持现状（gate 只拦 `SOURCE`）**。裁决原文：「现在默认就是升级使用原生方式」。
>   既然升级的默认且唯一形态就是平台原生安装包，检查与下载路径不再按"安装来源"分叉；
>   `uv`/`pip`/`pipx` 装的副本会收到同一提示并跑同一个安装器，该错配登记为**已知限制**，
>   本轮不加 `InstallFlavor` 档位、不改 gate。若后续需要按来源分流，另开批次裁决。
> - ⑦ 的未闭环清单相应收敛为：B2（待 Windows 真机判别）、F3（需重新示险 / ADR 判定）、
>   F4/F6/F8（既有登记）。
>
> ⑨ **B2 实施（Windows wrapper 编码）**：放弃"先判别再改"的路线 —— 编码行为随控制台代码页
> （936 / 65001 / 437）、终端（conhost / Windows Terminal）、PowerShell 版本、以及输出是否被
> 重定向而变，单机字节证据不构成规格。改为三层一起绕开：脚本走 `-EncodedCommand`
> （base64(UTF-16LE)，argv 全 ASCII，代码页不参与 argv），用户可见三行改走 `WriteConsoleW`
> （直接写 UTF-16 到控制台句柄，忽略代码页），控制台被重定向或 `Add-Type` 被组策略禁用时
> 回退 `[Console]`。`test_windows_wrapper_shape` 改为**解码脚本后断言**：argv 无任何非 ASCII、
> 脚本含 `WriteConsoleW` / `Write-UpdateMessage`、三条文案齐全、无 `Write-Host`、退役符号
> 仍为零。真实控制台渲染无法在 CI 复现（英文 runner、代码页非 936），故 `test-plan.md` 第 8 项
> 由"待做"改为**合并前必做**（936 实机跑缺包与假安装两条路径并留证）。
> ⑩ **F3 责任人裁决（2026-12-09，A 方案：接受并留档）**：接受"明文 HTTP + 零内容校验 +
> 执行 OS 级安装器"。裁决原文：「都是在内网，外部人员访问不了」「也可以维持现状，这个保护
> 也不是必须的」。据此 §8 的 ADR 判定按"已重新示险、责任人接受"登记（是否另立 ADR 条目由
> 责任人指示，本条不自行判定）；残余风险显式登记为：链路窃听/中间人可替换安装包、Linux 本地
> `.deb` 无签名校验、检查服务被拿下即等于可发安装程序。**触发重议条件**：内网边界变化（对外
> 暴露、加代理/CDN、跨网段），或后端开始下发未签名制品。
> ⑦ 的未闭环清单最终收敛为：F4/F6/F8（既有登记）。
>
> ⑪ **文案改 ASCII（责任人 2026-12-09 选 A，收口 ⑨ 的最后一层；已被 ⑬ 撤销，恢复中文）**：⑨ 把文案交给
> `WriteConsoleW`，但 `Add-Type` 被组策略禁用时只剩回退路径、仍受代码页影响。ASCII 在
> 936 / 65001 / 437 下字节完全相同，所以五条 wrapper 文案改为英文（"AIxCoding could not
> start the installer…" 等），与本 PR 之前的 `Update failed - see the output above.` 同语言，
> 文案层不再依赖任何编码机制。`-EncodedCommand`（argv 全 ASCII）与 `WriteConsoleW` 保留，
> 但只服务**安装包路径**——中文账户名仍可能出现在 `C:\Users\<名>\AppData\...`。POSIX 侧
> 共用同一组常量，文案随之变英文（其编码机制未变，`sh -c` 一直是 UTF-8 字节直通）。
> 新增 `test_wrapper_messages_are_ascii` 钉住"五条文案必须 ASCII"；`test_windows_wrapper_shape`
> 的文案断言改为引用常量。实机冒烟的性质随之变为"验英文行与中文路径行是否都正常"。
> 复跑门禁：auto_update + mock + logging_coverage **218 passed, 2 skipped**、ruff check /
> format 全绿、ty 三平台全绿、check_docs OK。
>
> ⑫ **Windows 实机冒烟跳过（责任人裁决 2026-12-09）**：裁决原文「Windows 936 实机冒烟
> 这个我没有，跳过」。据此 `test-plan.md` 第 8 项由"合并前必做"改为"责任人裁决跳过
> （无 936 实机）"，合并不再等这一项。残留缺口登记为：B2 的最终渲染只被 CI 的结构断言
> 覆盖（argv 全 ASCII、解码脚本断言），真实控制台未验证；因文案已改 ASCII，最坏情形限于
> "中文路径行可能乱码，英文说明仍可读"。若后续取得 Windows 环境，按 `manual-testing.md`
> 的"缺包"与"假安装"两条路径补测即可，不需改代码。
> 〔后续更正：第二轮评审已在代码页 936 真机实测通过，见 ⑬。〕
>
> ⑬ **文案恢复中文（第二轮评审 N1，责任人 2026-12-09）**：⑪ 把五条 wrapper 文案改成英文
> 违反 ADR-0010（定制面用户可见文案中文单语；例外须以可论证的英文使用场景为前提并在
> design 具名签认，本批不具备）。撤销 ⑪ 的文案语言决定，五条文案恢复为中文原文，POSIX 侧
> 随之恢复中文。可读性由传输与输出两侧保证，与文案语言无关：脚本以 base64 随 argv 传递
> （argv 全 ASCII），Windows 侧经 `WriteConsoleW` 写出（忽略控制台代码页）。第二轮评审在
> 代码页 936 的真机上实测：三条路径退出码正确，五条中文文案、中文路径行、系统中文异常
> 消息均可读，上轮乱码已消失——⑫ 记录的"无 936 实机、跳过冒烟"这一缺口由此关闭。
> `test_wrapper_messages_are_ascii` 撤销，改为 `test_wrapper_messages_are_chinese` 钉住
> ADR-0010 口径。
>
> ⑭ **启动握手与 Windows 输出收口（第二轮评审 N2/N3/N4，责任人 2026-12-09 选定启动握手）**：
> ⑬ 恢复中文后，可读性依赖 `-EncodedCommand` 与 `Add-Type`（`WriteConsoleW`）；而受管机器的
> AppLocker / 受限语言模式可能在脚本第一句执行之前就把它拦掉。此前 TUI 在 spawn 成功后
> 立即退出——wrapper 一旦被拦，用户面对的是"程序已关、安装器没出现"。处置（N2）：wrapper
> 脚本的第一句写「已启动」标记 `<config_dir>/update-wrapper-started`，`start_update_and_exit`
> 先删旧标记再 spawn，标记出现后才 `exit_app()`；wrapper 报到前已退出（`poll()`）或
> `WRAPPER_STARTED_TIMEOUT_SECONDS`（10 秒）内未报到，则终止 wrapper、记 ERROR、返回
> False，会话保持不动。未采用绕开 `-EncodedCommand` / `Add-Type` 的改法（与 ⑬ 的中文
> 可读性依赖相冲突）。实现要点：
> - Windows 报到只用 cmdlet（`New-Item` / `Set-Content` / `Split-Path`）：受限语言模式下
>   .NET 方法调用被禁、cmdlet 仍可用，报到本身不得依赖宿主可能禁止的能力；写标记包在
>   `try/catch` 内，写不出标记＝握手超时＝失败关闭；
> - 用户文案与 spawn 失败同一句（「自动更新启动失败：更新助手未能启动，本次不会退出程序。」），
>   提前退出的退出码 / 超时只进 detail 日志；终止 wrapper 为尽力而为（kill + 回收）；
> - 代价：点「立即更新」到界面关闭之间多一段等待（POSIX 毫秒级，Windows 为 PowerShell
>   启动时间），该等待同步阻塞事件循环；
> - **N3**：`$ProgressPreference = 'SilentlyContinue'` 置于脚本首行，stderr 被重定向时不再
>   输出 `#< CLIXML` 进度噪声；
> - **N4**：缺包与启动失败两段报告由"三行分写 stderr / stdout"改为一次 `Write-UpdateMessage`
>   （各行 `-join "`r`n"`，统一走 stderr 句柄），重定向下不再乱序；POSIX 侧三行本就顺序写
>   同一 stderr，未改。
> 测试：`test_runner.py` 新增 POSIX e2e `test_wrapper_signs_in_before_the_parent_exits`、
> `test_start_update_and_exit_starts_the_wrapper_then_exits` 改为以报到为退出前提，新增旧标记
> 清除、报到前退出不退出程序、超时终止三条；`test_windows_wrapper_shape` 追加首行
> `$ProgressPreference`、报到先于等待循环、报到只用 cmdlet、`Write-UpdateMessage` 恰三次调用
> 四条断言；`test_coverage.py` 新增 `test_wrapper_silent_error_double_write`。
> **R13 ③ 类新增 1 条测试豁免（责任人 2026-12-09 批准）**：`test_runner.py` 新增
> `skipif(not WIN32)`（`_NEEDS_POWERSHELL`），用于真 PowerShell 5.1 的两条 e2e——
> `test_windows_wrapper_signs_in_before_the_parent_exits`（父进程存活时已启动标记已写出）与
> `test_windows_wrapper_reports_a_missing_package_without_clixml_noise`（退出码 1、stderr 恰三行、
> 不含 `#< CLIXML`）。理由：真实控制台只有 Windows 才有，`-EncodedCommand` 脚本在 POSIX 上无法
> 等效运行；已尝试的正当路径＝解码脚本后的结构断言，它钉不住握手时序与 stderr 上的进度噪声。
> 就地注释留痕于 `_NEEDS_POWERSHELL` 定义处。重定向下输出走 `[Console]` 回退、编码随控制台
> 代码页，故这两条只断言形态与噪声，不断言中文文案（中文可读性仍以 936 真机冒烟为准）。
> 本批豁免清单由 2 条增至 3 条（类别仍为 R13 ② / ③ 两类）。
> **未验证**：这两条用例在开发机上只被跳过（无 `pwsh`），首次真实执行将是 Windows CI；936
> 环境下的中文渲染仍待评审方复测。
> **已知限制**：系统策略拦截 wrapper 脚本的机器上自动更新无法启动，用户每次只会看到上述
> 启动失败提示，需手动安装。

> 2026-12-22（三十六）**后端改为直接下发原生安装包（无外层 zip）：移除客户端解压步骤**。
> 触发事实：后端 `artifact.url` 不再返回 `release-installers-...zip`，而是直接返回该平台
> 安装程序文件（Windows `.exe`/`.msi`、macOS `.pkg`、Linux `.deb`/`.rpm`）；按用户指示
> "下载改成直接是安装包，保持原有不同平台的逻辑"，修订三十四的 zip 包裹/解压链路退役。
>
> ① **包形态与校验（flow）**：只接受安装程序后缀（`.exe`/`.msi`/`.pkg`/`.deb`/`.rpm`），
> 拒绝 `.zip`/`.tar.gz` 归档与旧 `aixcoding-cli.exe` 便携入口；在 `.part` → 正式名
> `replace` 后校验 ≥1024 字节 + 容器 magic（`.exe`→`MZ`、`.msi`→OLE
> `D0 CF 11 E0 A1 B1 1A E1`、`.pkg`→`xar!`、`.deb`→`!<arch>\n`、`.rpm`→
> `ED AB EE DB`），任一不符写 detail「新版本安装包校验失败：…」、删除文件并返回 None。
> 下载完成直接返回该安装程序路径，不再调用 `_unpack_installer`。
>
> ② **退役解压逻辑**：删除 `_unpack_installer`、`_safe_member_path`、
> `_is_installer_member`、`_member_name`、`_PACKAGE_SUFFIX`/`_PACKAGE_MAGIC`/
> `_UNPACKED_DIR_NAME`；`_drop_cached_package` 仍清理遗留 `unpacked/` 目录（仅用于删除
> 旧版本缓存，不再写入）。无文件名 URL 的兜底名带当前平台安装程序后缀
> （`_DEFAULT_PACKAGE_SUFFIXES`：win32 `.exe` / darwin `.pkg` / linux `.deb`）。
>
> ③ **复用与元数据**：`package.json` 的 `package` 直接记录安装程序文件名，删除
> `installer` 字段；`_find_ready_package` 每次启动重验该文件，失败即删包、元数据与
> 遗留 `unpacked/`；旧修订 34 缓存（zip + unpacked）因后缀/文件校验不过自然淘汰。
>
> ④ **平台启动逻辑不变**：runner 仍按平台模拟双击——macOS `open <pkg>`、Linux
> `xdg-open <deb>`、Windows `Start-Process <exe>`；等待父进程退出、就绪弹框、失败三行
> 提示、启动握手与中文文案口径均不变。
>
> ⑤ **mock**：默认 `artifact.url` 改为直接指向
> `release-installers-<platform>-v<version>.<ext>`（`.exe`/`.pkg`/`.deb`，假字节带对应
> magic）；旧 `.zip`/`.tar.gz` 路由保留用于归档形态对比演练；README/测试同步。
>
> ⑥ **测试**：`test_flow.py` 重写直接安装包校验/下载/复用/旧缓存清理用例；
> `test_update_server.py` 断言默认 URL 直接返回带 magic 的安装包（非 zip）；
> `mock/update/README.md` 同步。实跑：auto_update + mock + logging_coverage
> **186 passed, 2 skipped**；ruff/format、ty 目标路径全过；完整定制套件 1833 passed、
> 49 skipped、6 failed（`telemetry/test_binary_cd.py` 因本机缺 `sha256sum`，与本次无关）。
>
> ⑦ **被本条取代的正文**（R10 原行不改写）：修订三十四①②③（zip 校验、客户端解压到
> `unpacked/`、`package.json.installer` 字段与元数据路径归一）、修订三十三②的扩展名说明
> 由本条①取代；修订三十四⑧的 mock 默认 URL 改为本条⑤。
>
> ⑧ **评审非阻塞观察处置（2026-12-22）**：① 明确 `_safe_url_basename` 兜底边界——
> 仅在无 basename（空/`/`/`.`/`..`/`package.json`/设备名）时按平台补安装程序后缀；
> **有 basename 但无安装程序后缀**（如 `http://host/download`）不猜扩展名，保持原样并在
> `_package_problem` 被后缀白名单拒绝（安全降级，不下载为可执行目标）；②
> `runner.py` 模块 docstring 修订号补全为 `revisions 33/34/36`。评审结论 Approve、无
> blocker。
>
> 零上游文件、R2 清单（3 个上游文件及各自行数）未变、零登记号、零新增豁免（`stat`/
> `zipfile` 移除，`shutil` 仍为标准库）；按 DEVELOPMENT §4.1 不触发重签，头部签认字段保持
> 责任人 2026-11-12 本人落盘值。本条由 AI 追加、git 留痕；同批 requirements / test-plan /
> manual-testing / verification / self-review / plan 同步。

> 2026-12-22（三十七）**PR #195 Peer Review B1/B2 修复：部分响应与截短缓存拒绝、按平台限制安装包类型**。
> 评审基线提交 `17f55121`（本批唯一提交）；B1/B2 均为 confirm blocker，本次一并闭环：
>
> ① **B1 下载部分响应与截短缓存**：`_download_package` 在 `raise_for_status()` 之后
> 拒绝非 200 或带 `Content-Range` 头的响应（HTTP 206 片段不再写入或替换正式文件），
> 拒绝无法解析的 `Content-Length` 头；声明了 `Content-Length` 时必须与实际落盘字节数
> 一致，否则删 `.part` 并返回 None（不登记、不弹就绪框）。下载写入包后
> `_write_package_meta` 将实际落盘字节数记为 `size`（`stat` 失败或长度为 0 不写元数据）；
> 复用 `_cache_problem` 要求元数据 `size` 为有效正整数且等于文件当前字节数，缺失
> （修订 36 旧元数据）或不等（下载后被截短，即使仍大于 1 KiB 且文件头有效）一律按坏
> 缓存处理：连同 `package.json` 与遗留 `unpacked/` 删除，随后由同一流程重新下载。
>
> ② **B2 跨平台安装包**：平台判定统一走共享模型 `get_platform().os_name`（移除
> `sys.platform` 分支与导入）；集中维护 `_PLATFORM_INSTALLER_SUFFIXES`（`windows`：
> `.exe`/`.msi`；`macos`：`.pkg`；`linux`：`.deb`/`.rpm`）与 `_PLATFORM_DEFAULT_SUFFIXES`
> （`.exe`/`.pkg`/`.deb`）。`_package_problem` 的后缀白名单改为当前平台允许集合（未知
> 平台为空集，fail closed），下载落盘校验与缓存复用共用同一校验，因此即使 manifest
> 省略 `artifact.platform`，Windows 也会拒绝 `.deb` 等跨平台包；同版本 URL 纠正为
> 本平台安装包后，旧错误平台缓存被删除并重新下载。
>
> ③ **测试**：`test_flow.py` 平台默认固定为 Linux（autouse fixture），平台用例经
> `_pin_platform` 参数化——新增 HTTP 206/`Content-Range` 拒绝、`Content-Length` 截短
> 拒绝、>1 KiB 截短缓存拒绝、无 `size` 旧元数据拒绝、截短缓存删除后重下成功、跨平台
> 下载拒绝、跨平台缓存拒绝及 Windows 同版本纠正 URL 后清错缓存重下；`_package_problem`
> 按平台参数化正反（允许/拒绝集合与 magic），旧 `aixcoding-cli.exe` 拒绝在 Windows
> 平台下验证；确认下载用例断言元数据 `size`。
>
> ④ **文档**：requirements / test-plan / manual-testing / verification / self-review / plan
> 同步；mock 与 runner 无需改动。零上游文件、R2 清单未变、零登记号、零新增豁免；按
> DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任人 2026-11-12 本人落盘值。

> 2026-12-22（三十八）**PR #195 独立复审 N1/N2 及 N3–N8 处置**：
>
> ① **N1（blocker，传输编码）**：`_download_package` 统一发送
> `Accept-Encoding: identity`。httpx `iter_bytes()` 产出**解码后**字节，而
> `Content-Length` 是**编码后**长度（RFC 9110 §8.6）；修订三十七的逐字节比对在
> 服务器协商 gzip 时必然误拒（`written=解码后 8192` vs `Content-Length=压缩后 47`），
> 导致用户永久看到下载失败。安装包本身已压缩，传输层 gzip 无收益；改为显式
> identity 并新增 `httpx.MockTransport` + `Content-Encoding: gzip` 协商用例钉住请求头
> 与成功落盘。同时澄清 `Content-Length` 比对的防护范围：只防传输截断/缓存损坏，不防
> 同源明文服务器自报截短长度（真实性仍由平台签名承担）。
>
> ② **N2（major，`.msi`/`.rpm` 启动覆盖）**：mock `_fake_installer_bytes` 补 `.msi`
> （OLE 头）/`.rpm`（`ED AB EE DB`）；`test_runner.py` 补 `.msi` 的
> `Start-Process -FilePath` 断言与 Linux `.rpm` 的 `xdg-open` 断言；**已知限制**：
> `.msi` 走 Windows shell 文件关联（`msiexec`）、`.rpm` 走桌面 `xdg-open`，真实
> 安装器启动未实机验证；关联缺失/策略拦截时落入 wrapper 启动失败三行错误提示。
>
> ③ **N3/N4/N8 文档勘误（R10 不改写原行，自本条生效）**：
> - 修订三十六② 写的 `_DEFAULT_PACKAGE_SUFFIXES`、键 `win32/darwin` 被修订三十七
>   `_PLATFORM_DEFAULT_SUFFIXES`、键 `windows/macos` 取代；修订三十六“删除
>   `_UNPACKED_DIR_NAME`”实际是改名为 `_LEGACY_UNPACKED_DIR_NAME` 保留旧目录清理；
> - 修订三十七②“未知平台为空集 fail closed”归因勘误：`detect_platform()` 的 else
>   分支把非 Windows/macOS 一律映射 `linux`，真正的未知平台闸门是请求侧
>   `client.py::_PLATFORMS`（`sys.platform`）；flow 的 `_allowed_installer_suffixes`
>   空集仅为平台探测失败/键更动时的防御性 fail-closed。三套平台判定并存（flow 用
>   `get_platform().os_name` 做包校验、`client.py` 用 `sys.platform` 做请求契约、
>   `runner.py` 用 `sys.platform` 做宿主启动分支），已在 `flow.py` 常量与 helper 注释
>   交叉说明；
> - 修订三十七②“移除 `sys.platform` 分支与导入”仅指 `flow.py`（测试同步改为
>   `_pin_platform`），`runner.py`/`client.py` 的 `sys.platform` 用法保留。
>
> ④ **N5/N6/N7**：`_replace_partial` 在 `Path.replace` 失败时先清同名目录/阻塞目标
> 再重试（避免同名目录导致永久下载失败循环）；测试 fake `_Response.headers` 改用
> `httpx.Headers`（大小写不敏感）并覆盖小写 `content-range`；测试 autouse 平台默认目录
> 改为每用例 `tmp_path`（移除 `/fake-config` 盘根陷阱）。
>
> ⑤ **文档与门禁**：requirements / test-plan / manual-testing / verification /
> self-review / plan 同步；mock README 同步 `.msi`/`.rpm` 假包。零上游文件、R2 清单未变、
> 零登记号、零新增豁免；按 DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任人
> 2026-11-12 本人落盘值。

> 2026-12-22（三十九）**PR #195 第二轮评审 B3 修复：传输长度核对改用原始传输字节**：
>
> ① **B3（confirm blocker）**：`iter_bytes()` 返回解码后内容，`Content-Length` 是编码后
> 长度；网关/代理即使收到 `Accept-Encoding: identity` 仍可能返回 gzip 编码响应（完整
> 200 但正文 4208 字节、解码 8192 字节），修订三十八用解码后 `written` 与声明长度比较
> 仍会误拒并删 `.part`，持续压缩时自动更新永久失败。**修复**：流读完后用
> `response.num_bytes_downloaded`（HTTPX 原始传输字节计数）核对 `Content-Length`；
> 落盘内容与 `package.json::size` 仍取解码后实际写入字节（由 `_write_package_meta`
> 记录、复用 `_cache_problem` 校验）；`Accept-Encoding: identity` 保留为减少压缩的
> 请求偏好，不再是正确性前提。206/`Content-Range`/非法长度头/短正文/缓存截短的拒绝
> 逻辑不变；`Content-Length` 核对仍只覆盖传输截断与缓存损坏，不代表来源完整性。
>
> ② **测试**：新增 `test_complete_streamed_installer_is_ready_and_reused`（参数化
> `identity`/`gzip`），用真实 `httpx.MockTransport` + `httpx.ByteStream` 让 HTTPX
> 负责解码与传输计数：完整 200 时首次下载弹就绪框 1 次、落盘内容与原始安装包一致、
> 元数据 `size=8192`、请求头 `Accept-Encoding: identity`；第二次同版本复用缓存不再
> 发起请求、再次弹就绪框。原 N1 用例改为同样使用 `ByteStream`。
>
> ③ **文档与门禁**：requirements / test-plan / manual-testing / verification /
> self-review / plan 同步。零上游文件、R2 清单未变、零登记号、零新增豁免；按
> DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任人 2026-11-12 本人落盘值。

> 2026-12-22（四十）**PR #195 第三轮评审 B4 修复：下载私有临时文件与替换失败不误删已发布安装包**：
>
> ① **B4（confirm blocker）**：修订三十八为 N5 新增的 `_replace_partial` 捕获所有
> `OSError` 并无条件删除正式目标（非目录分支 `_unlink_quietly(target)`）。两个同版本
> 实例共用 `name.part`：A 写完临时文件停在 `replace` 前，B 完成下载并替换发布
> `fixed.exe` 与 `package.json`；A 恢复时源 `.part` 已被 B 移走 → `FileNotFoundError`
> 进入清理分支删除 B 的正式安装包，B 确认后交给助手的是失效路径，用户退出后安装失败。
> **修复**：① `_download_package` 经 `_create_partial`（`tempfile.mkstemp(prefix=...,
> suffix=".part", dir=...)`）为每次下载分配同目录私有临时文件，失败只清理本任务
> 的 `.part`；② `_replace_partial` 仅在源 `.part` 仍存在且目标确认为同名目录时才清理
> 该目录并重试重命名（保留 N5 同名目录恢复），其余 `OSError`（源消失、目标被锁等）
> 直接上抛，绝不删除既有正式目标；`_unlink_quietly` 接受 `Path | None`。
>
> ② **测试**：新增 `test_concurrent_downloads_never_delete_the_published_installer`
> （线程事件强制 A 停在替换前、B 完成下载+元数据后 A 恢复；断言 B 的安装包存在、内容
> 一致、`size=8192`、下次 `_find_ready_package` 复用且无 `.part` 残留）、
> `test_failed_replace_preserves_an_existing_installer`（普通文件目标替换抛
> `PermissionError` 时目标内容保持、只清本任务 `.part`）、
> `test_replace_partial_missing_source_preserves_the_target`（源 `.part` 消失时保留目标）；
> N5 同名目录用例改为断言无 `*.part` 残留。
>
> ③ **文档与门禁**：requirements / test-plan / manual-testing / verification /
> self-review / plan 同步。零上游文件、R2 清单未变、零登记号、零新增豁免；按
> DEVELOPMENT §4.1 不触发重签，头部签认字段保持责任人 2026-11-12 本人落盘值。

## 0. 前置事实

1. **上游检查与本批并存**：上游 `app/update_check.py`（每日一次查 PyPI→GitHub，欢迎页
   静态提示条）内网不可达、静默失败——本批在其旁新增内网检测流，**不改上游检查
   逻辑**（D1 裁决项）。
2. **wire 契约已冻结**（`aixcoding/mock/update/`）：`GET {base}/api/v2/releases/check`
   四参数；200 manifest（`version`/`artifact.url`/`forceUpgrade`）/ 204 / 304 / 400；
   **版本比较在服务端闭环**，客户端不比较。
3. **ADR-0022 第 7 条预留**：`aixcoding.toml` `[update].base_url`，复用顶层
   `environment`；"服务路径由各自客户端持有"＝tier 地址表归 update 客户端自带；
   "字段只有在对应消费批次才实现"＝本批即消费批次。
4. **配置共享读取器已就位**：`service/aixcoding/config/`（`load_config()` 进程内缓存，
   环境变量 > TOML > tier 默认；`[model_catalog]` 节为同构先例）。
5. **TUI 启动挂接缝**：上游 `app/tui/app.py` push 主屏后 `create_task(_run_update_check)`
   （:1089-1090）为本批接线点；catalog 批次 C034（`main()` 内 lazy import）为同文件
   先例。
6. **对话框基建**：`app/tui/screens/dialogs/base.py::BaseDialog`（点击外部关闭可配、
   防重复 dismiss）；`ask_user.py` 有 escape-noop（不可取消）先例。
7. **installer 运行中阻断**：`installer.py:482` 拒绝 Chrys 运行中安装——更新必须发生在
   TUI 退出之后（wrapper 编排的根据）。
8. **0.28 资产**（R12 内容索引，分支 `main_aixcoding_cli_0.28.0_final`）：
   `update_detection.py`（178 行完整客户端，15s 总超时、`trust_env=False`、全吞错）、
   `config.py`（tier 表：PROD `82.187.34.98/csas` / DEV `81.89.182.150/csas`）、
   `tests/app/aixcoding/test_update_detection.py`（12.9 KB）。
   0.28 的 `AIXCODING_EXTENSION_*` + `aixcoding.yaml` 配置路径已被 ADR-0022 否决。
9. **登记高水位**：C157（2026-11-11 `--report` 实测）；strict 基线 109 行/150 marker/
   0 warning。
   > 2026-11-12 补记（记录档追加，不改写已签认原行）：上条 C157 为
   > 11-11 时刻的历史快照；本批按责任人「本批后移」裁决改用 C172/C173
   > （依据＝当前活跃登记最大 C166、C167-C171 已备案撤销且不复用）。§7
   > 的 111/152/0 是「相对本批基线 109/150 各 +2」的**内部对账口径**；
   > 他人批次落盘后全库实跑为 116 行 / 161 marker / 19 design /
   > 7 retired id / 0 warning，差值 5 行 / 9 marker 全来自并行批次，
   > 本批自身仍为 +2/+2。证据见 verification.md「责任人裁决：本批后移」。
10. **pytest 抑制先例**：C140 wiring 以 `PYTEST_CURRENT_TEST` 抑制进程内自动安装
    （`tests/guard/test_anchors.py:54-59`）——本批检测流同构采用，防上游 TUI 测试
    触发真实网络请求。

## 1. 裁决项

### 1.1 已随 requirements 定案（2026-11-11）

| # | 裁决 | 定案 |
|---|---|---|
| R-需求① | 执行深度 | c：确认后退出 TUI → 执行镜像安装脚本 → 成功后自动重启（恢复当前会话） |
| R-需求② | 弹框选项 | 立即更新 / 下次提醒（修订九：不持久化，下次启动再弹，原"当日不再弹"取消）/ 跳过此版本（持久化） |
| R-需求③ | 更新指令 | 镜像安装脚本（修订八：执行形态改"先下载到临时文件再执行"，弃管道，见 §3.4）：POSIX `curl -fsSL <镜像>/install.sh -o "$tmp" && bash "$tmp"`；Windows `Invoke-RestMethod -Uri <镜像>/install.ps1 -ErrorAction Stop \| Invoke-Expression` |
| R-需求④ | 失败处置 | 失败后停止：wrapper 打印错误、不重启，用户手动处置 |
| R-需求⑤ | 强更 | `forceUpgrade=true` → 仅"立即更新"、不可取消（启动时检查、无未保存工作） |
| R-需求⑥ | 检测源 | 并入内部化（方案 A）：冻结契约 + ADR-0022 配置 + mock 驱动开发验收 |

### 1.2 design 级裁决项

| # | 议题 | 裁决（2026-11-11，责任人） |
|---|---|---|
| D1 | 上游 PyPI/GitHub 检查的存废 | **并存保留**（零上游行为变化，内网静默失败无害，改动面最小） |
| D2 | 更新失败反复弹框/强更锁死的缓解 | **双临时文件**：①失败计数 `update-failures`——wrapper **仅在失败时追加一行，零删除操作**；②当日跳过标记 `update-skip-today`——flow 在计数 ≥3 时创建并**同时删除①**；标记存在且为今日 → **全天不做更新检查**，仅通知（"今日跳过、明日再试"）；用户删除②并重启 ＝ 立即重试。细则见 §3.2/§3.4/§3.5 |
| D3 | 重启命令解析 | 退出前 `shutil.which("aixcoding-cli")` 绝对路径（避免依赖 wrapper 环境 PATH），回退 `sys.argv[0]` resolve |
| D4 | 更新指令地址 | **从项目基地址派生**（2026-11-11 二轮修订，弃域名）：镜像根 ＝ 检测 base（`[update].base_url` > tier 默认，§2）的 origin（scheme+host）+ `/aixcoding/file/aixcoding`——与检测地址**同源同 tier**，一处配置同时移动两端；prod 实效 `http://82.187.34.98/aixcoding/file/aixcoding` |

## 2. 总体方案

```
src/chrys/service/aixcoding/
├── update/                          # 检测客户端（service 档：httpx/config/platform 全在射程内）
│   ├── __init__.py
│   ├── client.py                    # 0.28 update_detection.py 同构迁移 + forceUpgrade 消费
│   └── state.py                     # <config_dir>/aixcoding-update.json：checked_at/latest/
│                                    #   force_upgrade/skipped_version（修订九：asked_at 退役）
│                                    #   + 双临时文件读取：update-failures（计数，唯一写方＝
│                                    #     wrapper）/ update-skip-today（当日跳过标记，写方＝flow）
└── config/
    ├── types.py                     # +UpdateConfig(base_url)（aixcoding 树内，非 R2）
    └── loader.py                    # +[update] 节解析（逐字段降级，对齐 model_catalog 先例）
src/chrys/app/aixcoding/
└── update/                          # 流程编排（app 档：TUI 对话框 + 进程编排）
    ├── __init__.py
    ├── flow.py                      # 启动编排：gate → 状态读取 →（到期则）检测 → 弹框 → 处置
    ├── dialog.py (+ .tcss)          # UpdateConfirmDialog（BaseDialog 派生）
    ├── runner.py                    # 退出-更新-重启 wrapper（detached 子进程，per-OS）
    └── commands.py                  # 更新指令 per-OS 默认 + tier 检测地址表
aixcoding/tests/auto_update/
├── test_client.py                   # 契约测试（mock update server 测试桩真起）
├── test_state.py                    # 节流/跳过/失败计数持久化
├── test_dialog.py                   # 选项可用性、强更不可取消（选项级逻辑 + Textual pilot）
├── test_runner.py                   # wrapper 命令 per-OS 构造断言 + file:// 假安装脚本端到端冒烟（成功/脚本失败/下载失败）
└── test_flow.py                     # gate 矩阵（CI/serve/pytest/SOURCE/开关）+ 状态联动
上游接线（R2，见 §4）：app/tui/app.py 一处 marker 行（C172）+
pyproject.toml 一条目录级 lint 豁免（C173，修订十四）
```

检测地址（责任人 2026-11-11 裁决：**参考项目既有配置，基础地址 + 路径拼接**——
完全对齐模型目录 `catalog.py` 的既有形态）：tier 表归 `commands.py`，键＝共享
environment（`load_config().environment`），dev/prod 与 auth/catalog **同主机**
（一次部署一对 tier，对齐 `catalog.py::_CATALOG_BASES` 及其 drift test 先例），
local 指向 update mock：

| environment | 检测 base | 说明 |
|---|---|---|
| prod | `http://82.187.34.98/csas` | 与 auth（`environments.py:42`）/ catalog（`catalog.py:122`）同主机 |
| dev | `http://81.89.182.150/csas` | 同上（`environments.py:41` / `catalog.py:121`） |
| local | `http://127.0.0.1:7778/csas` | `aixcoding/mock/update/` 默认端口（非 auth 的 7777、非 0.28 telemetry-mock 的 4321） |

> 2026-11-12 补记（修订十八，记录档追加，不改已签认原行）：上表
> **local 行的现行值为 `http://127.0.0.1:7778`**（无 `/csas`），
> 与 `catalog.py` 的 local 同构——本地 mock 从 origin 直出、不
> 模拟真实部署主机的前缀；prod/dev 两行不变。`/csas` 属部署前缀，
> 不属于冻结路径段，故 §0 前置事实 2 的 `GET {base}/api/v2/
> releases/check` 口径本就正确、无需改动。

完整检测 URL ＝ base + `api/v2/releases/check`（`catalog_url()` 同构拼接）。
优先级：`[update].base_url`（TOML）> tier 默认（`catalog_base_url()` 同构；不设
update 专用环境变量——ADR-0022 未预留）。配套 **drift test** 钉死 dev/prod 与
auth 主机一致（`test_catalog_sync.py` drift 先例）。**更新指令的镜像根同源派生自
同一 base**（origin + `/aixcoding/file/aixcoding`，§3.6）——本表既是检测地址表，
也是镜像根的源；`[update].base_url` 覆盖时检测与更新指令整体移动。

## 3. 模块设计

### 3.1 client.py（检测客户端，R12 同构迁移 + 增强）

0.28 逻辑平移：四参数构造（clientType=cli / platform=sys.platform / arch 映射
amd64→x64、x86→x64 / currentVersion 严格 SemVer）、`asyncio.timeout(15)` 总上界、
`trust_env=False`、单发无重试、全吞错返 None、debug 级日志（含 wire URL 与 body 截断）。

本批增强：`AppUpdate` 增加 `force_upgrade: bool`（manifest `forceUpgrade` 消费——
0.28 明确不消费，本批按 R-需求⑤消费）；`artifact.url` 继续解析但不用于执行
（更新指令按 R-需求③走镜像脚本，`artifact.url` 留作后续批次可能的直装通道，不删解析）。

base 解析（`catalog.py::catalog_base_url()/catalog_url()` 同构）：
`load_config().update.base_url or _TIER_BASES[load_config().environment]`，
URL ＝ base + `RELEASE_CHECK_URL_PATH`（`api/v2/releases/check`）。

### 3.2 state.py（状态文件）

`<config_dir>/aixcoding-update.json`（原子写，复用 `foundation/platform/files.atomic_write_text`）：

```json
{"checked_at": 0.0, "latest": "", "force_upgrade": false,
 "skipped_version": ""}
```

- **checked_at**：24h 节流（时钟回拨视为已过一天，对齐上游 `update_check.py:222` 语义）；
- ~~asked_at~~（修订九退役）：原"稍后提醒当日去重"——语义改为"下次提醒"后无
  可记之物；旧状态文件中的该字段读取时忽略；
- **skipped_version**：跳过版本；新版本（`latest` 变化）自动恢复提示；
- **双临时文件**（D2，独立于上述 json；落 config_dir 而非系统临时目录——后者可能
  被重启清理，且用户需能按提示手工删除）：
  - `update-failures`（失败计数）：**唯一写方＝wrapper，仅在失败时追加一行、零删除
    操作**（§3.4）；flow 启动时消费——mtime 非今日 → 整体删除（"明日再试"＝计数
    不跨日）；行数 ≥3 → 创建 skip-today 标记并删除本文件；
  - `update-skip-today`（当日跳过标记）：flow 创建；存在且 mtime 为今日 →
    **全天不做更新检查**（含网络检测与弹框），仅发一次通知；mtime 非今日 →
    flow 删除后正常流程。用户手工删除本文件并重启 ＝ 立即重试。

缓存重显判定（无网络时的弹框依据，修订九）：`latest` 非空、`latest != __version__`、
`latest != skipped_version` → **每次启动都弹**（"下次提醒"不再做当日抑制）。
不做本地版本大小比较（契约：比较在服务端；字符串不等即"该缓存仍适用"，
服务端降级推送等脏数据场景由 204/新缓存自然收敛）。

### 3.3 dialog.py（确认框）

`UpdateConfirmDialog(BaseDialog)`，构造参数 `(update: AppUpdate, on_confirm: Callable[[], None])`：

- 文案（msg() 借壳 key，en fallback + zh-Hans po，对齐 tui 批次 i18n 先例）：
  标题"发现新版本 {version}"；正文"更新将关闭当前窗口。请确认当前工作是否已保存，
  如未保存请先保存后再更新。"；
- **普通版本**：三按钮（立即更新 / 下次提醒（修订九） / 跳过此版本）；Esc/点击外部＝
  下次提醒（`BaseDialog` 默认语义）；按钮键盘切换：Tab 与**左右方向键**均可
  （`ConfirmDialog` 同款 `switch_focus` 为方向键路径），`on_mount` 显式聚焦
  "立即更新"（save.py/vision_unsupported.py 先例）；焦点高亮为
  `DescendantFocus/Blur` 驱动的**内联样式**（修订十二：DEFAULT_CSS 在
  本 App 输给 chrys.tcss，App 自带焦点标记仅 70% 透明度变暗不可见）；
- **强更**（`force_upgrade=True` 且 `force_failures < 3`）：仅"立即更新"；
  `dismiss_on_backdrop=False` + escape noop binding（ask_user.py:47-50 先例手法）；
- 按钮动作经 `on_confirm` 回调交 flow 处置（对话框不持有 runner 依赖，便于测试）。

### 3.4 runner.py（退出-更新-重启编排）

确认"立即更新"后：

1. **退出前解析**（TUI 进程内）：relaunch 命令（D3：`shutil.which("aixcoding-cli")`
   → 回退 `Path(sys.argv[0]).resolve()`）+ 会话参数（当前会话 id，`-s <id>`；获取
   通道实施时核对公共访问器，不可得则降级为不带 `-s`）+ 当前 PID；
2. **spawn detached wrapper**（stdout 继承当前终端——TUI 退出后输出可见；失败
   输出末尾追加条件式提示行，见修订十）：
   - POSIX：`sh -c 'while kill -0 <pid> 2>/dev/null; do sleep 0.2; done; tmp=$(mktemp) || exit 1; if curl -fsSL <install_url> -o "$tmp" && bash "$tmp"; then rm -f "$tmp"; exec <relaunch>; else rm -f "$tmp"; date +%s >> <failures>; echo <错误提示> >&2; exit 1; fi'`，
     `Popen(..., start_new_session=True)`；
   - Windows：`powershell -NoProfile -Command 'while (Get-Process -Id <pid> ...) { sleep }; try { Invoke-RestMethod -Uri <install_url> -ErrorAction Stop | Invoke-Expression; <relaunch> } catch { Add-Content <failures> <时间戳>; Write-Error <错误提示>; exit 1 }'`，
     `CREATE_NEW_PROCESS_GROUP`；精确语法实施期 Windows 实机冒烟定稿；
   - **先下载再执行（修订八）**：绝不使用 `curl | bash` / `irm | iex` 管道——
     管道退出码取执行端，下载失败（404）时空输入仍退出 0，wrapper 会误判成功
     并重启（首次人工冒烟实发）。`-ErrorAction Stop` 必须挂在下载命令本体
     （`Invoke-RestMethod`）而非尾部执行命令；临时文件在成功/失败两分支各自
     清理，不属于 D2 约束的 flow 状态文件；
3. `app.exit()`（上游 API，无需上游改动）。

等待父进程退出是硬前提（前置事实 7：installer 阻断运行中实例）。其他终端里的
Chrys 实例由安装脚本自身的进程检查处理（在终端中可见阻塞提示，用户可处置）。

**失败计数（D2）**：`<failures>` ＝ `<config_dir>/update-failures`。wrapper **唯一的
文件操作＝失败时追加一行**——安装前/成功后均不删除（计数消费与重置全部由 flow 在
下次启动时完成，§3.5），失败同时打印错误摘要并 `exit 1`（不重启，R-需求④）。
wrapper 是外部 shell 进程，追加一行是其原生能力。

### 3.5 flow.py（启动编排）

接线行调用 `start_internal_update_flow(app, screen)`（内部 `create_task`，返回 task
供测试断言）。流程：

1. **gate**（全豁免，静默返回）：上游设置 `app.update_check` 关（读取通道实施时核对，
   优先 ChrysApp settings 句柄公共访问器）；`running_under_textual_web_driver()`（serve）；
   `CI` 环境变量（对齐上游 `_running_in_ci`）；`PYTEST_CURRENT_TEST`（前置事实 10
   先例）；`detect_install_flavor() is SOURCE`——**可被 `AIXCODING_UPDATE_FORCE=1`
   单独越过**（修订七：本地冒烟逃生门，仅此一项，其余豁免照常生效）；
2. **失败计数闸**（D2，双临时文件，按序判定）：
   - `update-skip-today` 存在且 mtime 为今日 → **全天不做更新检查**，发一条 TUI
     通知（"更新已连续失败 3 次，今日跳过、明日自动重试；如需立即重试，删除
     <标记文件路径> 后重启软件"）后返回；mtime 非今日 → 删除标记，继续；
   - `update-failures`：mtime 非今日 → 整体删除（计数不跨日），继续；行数 ≥3 →
     创建 skip-today 标记 + 删除本文件 + 发上述通知后返回；行数 <3 → 正常流程；
2.5. **弹框等待启动窗口结束**（修订十三，取代修订十二的 30s 硬延迟）：
   两阶段——phase 1 等 `AgentLoadDialog` 出现（grace 5s，快速构建可能
   不出现），phase 2 等屏幕栈无任何模态（上界 10min）——弹框在引擎
   构建完成后立即出现，而非固定等待；
3. 读 state：缓存重显判定（§3.2）成立 → 弹框；
4. `checked_at` 超 24h → `client.check_for_update()`（后台 daemon 线程承载网络，对齐
   上游 `_fetch_in_background` 的"DNS 挂起不拖退出"手法）→ 写 state → 重显判定 → 弹框；
5. 弹框回调处置：立即更新 → runner（§3.4）；下次提醒 → 无需记录（修订九）；跳过 → 写
   `skipped_version`。

### 3.6 commands.py

- 镜像根**从项目基地址派生**（D4 二轮修订）：`mirror_root = origin(base) +
  "/aixcoding/file/aixcoding"`——`base` 即 §3.1 的检测 base（`[update].base_url` >
  tier 默认），`origin()` 取其 scheme+host（`urlsplit`，auth `_replace_origin`
  同构手法）；路径 `/aixcoding/file/aixcoding` ＝ 文件镜像目录布局
  （internal-installer 考古值，与 install 脚本内部默认同源）——prod 实效
  `http://82.187.34.98/aixcoding/file/aixcoding`，`[update].base_url` 覆盖时
  检测与镜像根随之整体移动；
- `install_script_url() -> str`：`{mirror_root}/install.sh`（POSIX）或
  `{mirror_root}/install.ps1`（Windows）——wrapper 先下载到临时文件再执行
  （修订八：原 `update_command()` 管道形态已删，见 §3.4）；
- tier 检测地址表（§2）。

## 4. 上游改动清单（R2）

| # | 文件 | 改动 | 行数 | marker |
|---|---|---|---|---|
| 1 | `src/chrys/app/tui/app.py` | push 主屏后、上游 `_update_check_task` 旁新增接线行：`start_internal_update_flow(self, screen)`（lazy import 对齐 C034 手法） | +4（含 marker 注释与 import） | C172 |
| 2 | `tests/architecture/trajectory_wait_manifest.json` | 生成产物刷新（守卫命令 `uv run python -m tests.support.trajectory_wait_inventory`）：`check_for_update` 的 3 个网络等待以默认 fail-closed `unresolved` 规则入册（15s 总上界、无控制流交接语义，与 catalog 网络等待同类） | +7 | 免 marker（JSON 无法携带注释，守卫强制同批刷新） |
| ~~3~~ | ~~`locales/chrys.pot`~~ | **取消**（修订六：文案改 `login.py` 同构纯字符串常量，不走 i18n 流水线） | — | — |
| ~~4~~ | ~~`locales/zh-Hans/LC_MESSAGES/chrys.po`~~ | **取消**（同上） | — | — |
| 5 | `pyproject.toml` | `[tool.ruff.lint.per-file-ignores]` 新增单条目录级豁免 + 就地 R3 marker 注释（修订十四，R13 集中化） | +3 | C173 |

**零改动**：上游 `update_check.py` / `screen.py` / `chrome.py` / `installer.py` /
`settings.py`（开关复用既有 `app.update_check` 键，不改声明）。

上游测试连带预估：接线行位于 TUI mount 路径，上游 TUI 测试（CI 内跑，`CI` 变量在）
被 gate 豁免；本地无 `CI` 时被 `PYTEST_CURRENT_TEST` 豁免——预期零红面。若实施期
出现红面，按三分类口径甄别后随发现随登记（catalog-sync 先例）。

## 5. 备选方案对比

**对比一：检测流挂点**

| 方案 | 否决理由 |
|---|---|
| A（采纳）app.py mount 路径接线一行 | 最小刀口；catalog C034 同文件先例 |
| B 改上游 `for_this_copy` 返回值注入 | 改上游检查语义（D1 并存决策下不需要），R2 扩大 |
| C `app/aixcoding/startup/_TASKS` 追加 | startup 任务是同步 fail-safe CLI 级（headless/ACP 也跑），弹框需要 TUI 上下文与 asyncio task——语义错位 |

**对比二：更新执行位置**

| 方案 | 否决理由 |
|---|---|
| A（采纳）退出后 detached wrapper 执行 | installer 阻断运行中实例（前置事实 7）；Windows 替换运行中二进制失败 |
| B TUI 内直接执行更新指令 | 同上，且网络下载时长占住退出流程 |
| C 不执行、仅展示命令 | 不满足 R-需求①执行深度 c |

**对比三：状态承载**

| 方案 | 否决理由 |
|---|---|
| A（采纳）独立 `aixcoding-update.json` | 与上游 `update-check.json`（PyPI 检查）语义分离，互不污染；原子写基建现成 |
| B 复用上游 `update-check.json` | 上游缓存含 source 语义（pypi/github），混写引入跨形态误判（上游 :215 的教训） |
| C 无状态（每次启动都查都弹） | 修订九后该项顾虑消失（"下次提醒"即每次启动再弹）；跳过版本仍需持久化，state 文件保留 |

## 6. R12 迁移重审（0.28 → 0.35.1 基线）

| 0.28 形态 | 新基线同类机制 | 判定 |
|---|---|---|
| `src/chrys/aixcoding/update_detection.py` 平铺 | `service/aixcoding/{config,models}` 子包化 + ADR-0011 tier 落位 | **迁 `service/aixcoding/update/`**（tier=service：httpx/config/platform 依赖齐备；消费方在 app） |
| `AIXCODING_EXTENSION_*` + `aixcoding.yaml` 共享配置 | `aixcoding.toml` + `AIXCODING_ENVIRONMENT`（ADR-0022） | **换血**：`[update].base_url` + 共享 `load_config()`；旧路径零兼容（ADR-0022 第 6 条先例） |
| tier 表共享（telemetry/update 同 base） | 各客户端自持 tier 表 | **跟随**：update 自持（LOCAL 指向 7778 mock，非 0.28 的 4321） |
| header 徽章交互 | 上游欢迎页 notice（chrome.py） | **替换为本批确认框**（需求原意）；徽章与 notice 均不保留在内部流（上游 notice 随上游检查并存，见 D1） |
| 不消费 `forceUpgrade` | — | **增强消费**（R-需求⑤） |
| 测试 `tests/app/aixcoding/` | `aixcoding/tests/`（ADR-0001） | **迁 `aixcoding/tests/auto_update/`** |

## 定制点登记预告

（即 §7）

上游接触为单文件单 marker（TUI mount 路径接线行），按下表点级登记。
实施后跑 `--strict` 对账。

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| C172 | src/chrys/app/tui/app.py | AIxCoding update: internal release check + confirm dialog | 1 | 主屏 push 后接线 `start_internal_update_flow(self, screen)`——内网发布检测（冻结契约）+ 确认弹框 + 退出-更新-重启编排 | 低（新增 4 行接线，删除即完全回滚到上游检查行为） | 〔目录退役〕内网 update 服务与镜像安装器退役，或该流程被产品级方案取代 |
| C173 | pyproject.toml | AIxCoding update: Chinese full-width punctuation and locally-built wrapper argv | 1 | `src/chrys/app/aixcoding/update/*` 的 RUF001/S603 目录级豁免及批准注释（R13 集中化，修订十四） | 低（单条 lint 配置） | 〔目录退役〕该 app 定制目录退役，或中文文案回到上游 i18n 体系且该目录不再有固定 argv 的 subprocess 调用 |

`--strict` 预期：111 行 / 152 marker / 0 warning（相对基线 109/150 各 +2：C172 与 C173）。

> 2026-11-12 补记（记录档追加，不改写已签认原行）：登记号已按责任人
> 「本批后移」裁决由 C158/C159 改为 C172/C173（原号与并行批次
> `skills-aixcoding-dirs` 撞号），依据见 §0 补记。本行 111/152/0
> 保留为「相对本批基线」的内部对账预期；全库实跑为 `check OK —
> 116 registration row(s) / 161 marker(s) across 19 design(s),
> 7 retired id(s), 0 warning(s)`，差值来自他人批次落盘，本批自身
> 仍为 +2/+2。命令与完整输出见 verification.md「责任人裁决：本批后移」。

## 8. ADR 判定

**不触发**。checklist：①有被否决备选（§5 三组）但均为模块内实现选择，不约束未来
工作模式；②无新顶层目录/新机制/规范变更（配置契约 ADR-0022 已覆盖且本批即其预留
消费批次）；③"退出-更新-重启"编排是本需求独有流程，无跨批次复用承诺。ADR-0022
第 7 条"不得视为功能实施授权"＝本 design 承担实施授权（签认后生效）。

> 2026-12-09 补记（记录档追加，不改写已签认原行）：F3（明文 HTTP + 零内容校验 +
> 执行 OS 安装器）已重新示险并由责任人接受，判定、残余风险与重议条件见修订三十五⑩；
> 是否另立 ADR 条目由责任人指示，本条不自行判定。

## 9. 对上游隐式行为的假设

| 假设 | 依据 | 失效后果 |
|---|---|---|
| `BaseDialog` 可被子类化且 escape/背景关闭可关 | `dialogs/base.py:39`（`dismiss_on_backdrop` 参数）+ ask_user escape-noop 先例 | 强更框可被 Esc 逃逸——测试锚定（§10） |
| ChrysApp 存在当前会话 id 的可访问通道 | `app.py` `startup_session_id` / session 持久化体系 | 重启降级为不带 `-s`（新会话），功能不阻断 |
| `shutil.which("aixcoding-cli")` 在离线安装形态可解析 | internal-installer：alias 落 PATH（`~/.local/bin` 等） | 回退 `sys.argv[0]` resolve；仍失败则 wrapper 报错（Q4 停止语义） |
| detached 子进程继承 stdout 且在父进程退出后继续输出 | POSIX `start_new_session=True` 保留 fd；Windows 同 console 进程组 | 更新输出不可见——冒烟验收项（§13） |
| 上游 TUI 测试不因接线行红面 | gate 三重豁免（CI/PYTEST/开关） | 实施期红面按三分类甄别、随发现随登记（§4） |
| mock update server 可作测试桩起在随机端口 | `aixcoding/mock/update/server.py::create_server`（README 用法） | 契约测试改 httpx MockTransport 手写响应（降级，覆盖不减） |

## 10. 测试策略（细则见 test-plan.md）

- **test_client.py**：mock server 测试桩真起（`create_server`，port=0）：四参数正确性、
  200/204/304/400、`forceUpgrade` 解析、garbage/缺字段静默、tier 与 `[update].base_url`
  优先级（含 dev/prod 与 auth 主机一致的 drift 断言）、15s 总超时（slow 模式缩短
  断言）；
- **test_state.py**：24h 节流（时钟注入）、同日去重、跳过持久化与新版本恢复、原子写、
  双临时文件读取（计数行数/mtime 日期/标记存在性）；
- **test_dialog.py**：普通三选项、强更单选项 + Esc/backdrop 不关（Textual pilot）；
- **test_runner.py**：per-OS wrapper 命令串断言（含 PID 等待前缀、失败追加序、
  **零删除操作**、镜像根随 base 派生）、假命令端到端（fake 脚本写标记文件，
  验证等待-执行-重启序）；
- **test_flow.py**：gate 矩阵（开关/CI/serve/pytest/SOURCE）、失败计数闸（计数 ≥3 →
  建标记+删计数+通知+跳过；标记今日 → 全天不检查；计数/标记非今日 → 重置后正常弹）、
  缓存重显、三选项状态迁移；
- 平台豁免：Windows 专属命令构造断言在非 Windows skip（R13 形态＝skipif，理由＝
  被测路径依赖 Windows 真实 console 行为；批准指向＝本 design 签认；与
  internal-installer POSIX skip 同构）。

## 11. 风险与对策

| # | 风险 | 对策 |
|---|---|---|
| 1 | 更新指令持续失败 → 反复弹框/强更锁死 | D2 双临时文件：当日失败 ≥3 次 → skip-today 标记全天不做检查（明日自动重试；计数不跨日），删除标记＝立即重试（§3.2/§3.4/§3.5） |
| 2 | Windows wrapper 行为（console 输出/进程等待/`start` 语义） | 实施期 Windows 实机冒烟定稿；test_runner 假命令覆盖命令构造层 |
| 3 | 更新后旧二进制路径失效 | D3：退出前解析 PATH 绝对路径；回退 argv[0] |
| 4 | 镜像/检测地址迁移（服务器变更） | 两者同源于 tier 表（与 auth/catalog 同主机）——迁移由 tier 表与 drift test 联动暴露；`[update].base_url` 可整体覆盖逃生 |
| 5 | 服务端脏数据（`force_update` 推旧版本） | 客户端零本地比较（契约）；字符串不等重显的边界在 §3.2 注记 |
| 6 | 弹框打扰 | 24h 检查 + 同日去重 + 跳过版本三层收敛 |
| 7 | `--strict` 基线漂移 | 实跑前后对照（预期 +2/+2，§7） |
| 8 | **解压返回码容错 + 包无摘要校验叠加**：`unzip` 对 zip-slip 等恶意条目返回 1 并跳过，修订 27 的容错策略会继续执行包内其余内容；无 sha256 校验（修订 24 契约冻结）意味着篡改包可被部分执行（终审风险提示） | 依赖发布通道可信 + TLS/内网边界；wrapper 仅解压后运行包内 install，不对包内容做安全判定。若发布通道不可信，需先恢复 `artifact.sha256` 契约再谈完整性——客户端侧无法仅凭退出码区分"警告"与"跳过恶意条目" |

## 12. 回滚方案

revert 批次 PR 即净：上游 1 处接线行（C172）+ locales 生成条目随 i18n 流水线刷新；
其余全部为 aixcoding 树内新增。用户侧状态文件 `aixcoding-update.json` 残留无害
（无消费方后即死数据，可手工删除）。

## 13. 验收（对齐 requirements 验收口径）

1. mock server 驱动：有更新弹框（版本号 + 保存提醒文案）、三选项行为逐项正确；
2. "立即更新"端到端（假命令替身）：TUI 退出 → wrapper 等待-执行-重启序成立，
   relaunch 携带 `-s <当前会话>`；
3. 更新指令失败：wrapper 输出错误且不重启（Q4）；
4. "跳过此版本"跨启动持久，新版本恢复提示；
5. `forceUpgrade=true`：单选项且 Esc/backdrop 不可关；
6. 检测失败/无更新/开关关闭/CI/serve/pytest 全静默（gate 矩阵测试 + 冒烟）；
7. 检测请求符合冻结契约（test_client 对 mock server 断言）；
8. 上游测试不回归；`--strict` 111/152/0（§7 预期）；
9. Windows 实机冒烟：wrapper console 输出可见、等待-更新-重启链路（实施期执行，
   证据入 verification.md）。
