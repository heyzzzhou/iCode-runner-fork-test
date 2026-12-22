# Self-Review：TUI 自动更新流程（auto-update）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期），AI 不得代填。
AI 的自查结论不是签认；签认前 block 条目必须全数闭环。
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-11-12
- 确认意见：
- 评审 AI：Deepseek-V4-Pro（独立第二 AI，与开发 AI 不同源）
- 开发 AI：CodeBuddy / GLM5.3

> 双 AI 自审（SELF-REVIEW-HOWTO §三）：开发 AI＝CodeBuddy / GLM5.3，
> 评审 AI＝Deepseek-V4-Pro；2026-11-12 完成 1 轮独立评审，findings 与
> 处置见下「评审结论」。初版误记为「实施 AI 自查」，已按责任人提供的
> 标识更正（记录档追加，不触发重签）。终裁在责任人。
> 自查范围：本批次全部代码与文档。
> 修订记录：2026-11-11 初版（实施完成后）。
> 2026-11-11（二）首次人工冒烟后更新：修订八～十三（wrapper 弃管道、下次
> 提醒语义、失败提示行、启动窗口两阶段等待、焦点内联高亮）已并入自查。
> 2026-11-12（三）责任人裁决 R13 方案①（design 修订十四）：R2 清单新增
> `pyproject.toml`，5 处散落豁免集中为 1 条目录级条目，R13 block 清零；
> design 头部签认字段待责任人本人重签。
> 2026-11-12（四）独立评审（Deepseek-V4-Pro）findings 处置：责任人拍板
> 方案 3（最小处置）——补双 AI 身份与评审结论节，次要项以追加补记
> 清理，nit 项留理由不修；零上游改动、零重签、零提交。
> 2026-11-12（五）责任人裁决跨批次登记号撞号「本批后移」：C158/C159
> → **C172/C173**，design 事实源、四件文档与 `runner.py` 注释同步；
> `design.md` 的 R2 清单（3 个上游文件及行数）未变，按 §4.1 判定不
> 触发重签，头部签认字段保持本人落盘值。下方已签认正文及各历史节
> 中的 C158/C159 均为当时快照，按 R10 不改写；现状以本节、评审结论
> 节补记与 verification.md 为准。
> 2026-11-12（六）责任人裁决「按 B 执行」：两种更新弹框统一严格
> 模态（`dismiss_on_backdrop=False` + Esc noop），按钮为唯一退出
> 路径；明确**不支持英文**、不启动 ADR-0010 例外程序。改动落点
> `dialog.py` / `test_dialog.py` 与 design 修订（十七）＋五件活
> 文档补记；零上游文件、R2 清单未变、零 i18n/pot/po、零登记号、
> 零新增豁免，按 §4.1 不重签。下方已签认正文与历史节中的
> 「Esc/点击外部＝下次提醒」「强更框 Esc/backdrop 不可关」等陈述
> 均为修订十七前快照，按 R10 不改写；现状见本节与
> verification.md「弹框严格模态（修订十七）」。
> 2026-11-12（七）责任人裁决「确认只改 mock」＋「local 对应的
> 也去掉」：`client.py::_TIER_BASES["local"]` 与本地 mock
> `API_PREFIX` 两端同步去 `/csas`，路径描述四处、
> `test_client.py` 三处夹具与 tier 期望同步；freeze 的
> `api/v2/releases/check` 路径段、dev/prod 部署前缀、显式
> `base_url` 覆盖、镜像根 origin 派生、他人批次与考古快照
> 一律不动。design 修订（十八）＋五件活文档补记；零上游
> 文件、R2 清单未变、零登记号、零新增豁免，按 §4.1 不重签。
> 证据见 verification.md「local tier 去 /csas（修订十八）」。
> 2026-11-12（八）责任人粘贴 Peer Review 裁决报告并授权「按推荐
> 帮我修改吧」（推荐方案 A，design 修订十九）：评审基线
> `d764f4d5..951f8884`（4 提交、28 文件 +3975/-8），本机只读
> 复核 finding-A/B/C/D 与 design 措辞差均成立。处置：
> ① A：`test_runner.py` 三处 `skipif` reason 改如实口径（Windows
> CI 仅命令串断言、真实 console e2e 属冒烟 8）；
> ② C：`commands.py::mirror_root()` docstring 去掉「flow 判定
> 更新命令不可用」的不实说法，改述相对 URL 与 wrapper 失败兜底；
> ③ B：`runner.py::build_windows_wrapper()` 锚定安装脚本必须
> 以 `throw` 失败、`exit 1` 会绕过 catch 的约定；
> ④ D：`mktemp || exit 1` 不计数按评审建议驳回修复必要性，
> 仅留记录、代码零改动；
> ⑤ design 追加修订（十九）列明六处历史快照措辞差与
> §12 现行 R2 三文件，原行按 R10 不改写、不重签。
> **R13 就地注释**：本轮仅改定制目录两处 docstring 与测试
> reason，无新中文常量、无新 `subprocess` 调用，`pyproject.toml`
> 的 C173 就地注释与 2 类豁免条目数零改动。
> 评审 HOWTO ②「换 AI 交叉」为 Q1 建议非强制；本次同源 AI
> 独立性弱，是否补异源交叉由责任人裁决，方案 A 不补。
> 零上游文件、R2 清单（3 个上游文件及行数）未变、零登记号、
> 零新增豁免，按 §4.1 不触发重签。证据见 verification.md
> 「Peer Review 推荐方案 A 修复」。

## 2026-11-12 评审结论：通过

本节为独立第二 AI 评审后**追加**，不改变下方已签认正文；标识由责任人
2026-11-12 提供。

- 轮次：1 轮（Deepseek-V4-Pro 独立评审 → 责任人逐条拍板 → AI 修复）。
  如实申报：修复增量**未再调用评审 AI 复审**，以机器门禁复跑与责任人
  抽查为准（命令与结果见 verification.md「独立评审处置」）。
- blocker 处置（1 项）：`self-review.md` 头部缺「评审 AI / 开发 AI」、
  无「评审结论」节、初版「自查主体＝实施 AI」读起来像实现者自查，
  不满足 DEVELOPMENT §4.2 第 5 步与 R10 的评审 AI 记录要求 → **已修复**：
  补齐两个字段、更正主体表述、按 §三 模板新增本节（轮次 / blocker /
  未修项）。验证：`uv run python aixcoding/tools/check_docs.py --closure`
  （签认校验 OK）＋本节与 §三 模板逐项对照。
- 已修次要项（追加补记，不改写已签认原行）：
  - 第 2 项：R1/R2 摘要漏 `trajectory_wait_manifest.json` → 补记于 R1/R2 条目。
  - 第 3 项：「请求」节与头部「已确认」状态矛盾 → 补记于「请求」节。
  - 第 4 项：R13 漏第③类测试豁免（skipif）→ 补记于 R13 条目；PR 变更
    导览「新增豁免清单」在 plan.md 改列 2 条。
  - 附带：头部修订记录（三）「design 头部待重签」、R1/R2「须重签，见下」、
    R7「待 Smart Test 定稿」、R10「修订六后须重签」均为早期状态快照；
    现状＝design 与 self-review 头部均「已确认 / 2026-11-12」、
    `check_docs --closure` OK、最终态 Smart Test 已跑完（verification.md）。
    按 R10「记录档签一次、追加不重签」在此统一留痕，不改写原行。
- 未修项（次要问题，责任人 2026-11-12 拍板不修）：
  - `pyproject.toml:249-250` | R3/R13 批准注释拆两行、`R13 exemption
    ledger` 非规范清单名 | nit 级，`check_r3_markers` 已过、本批评审
    处置前 `--strict` 111/152/0 全绿；压成单行会连带 C173 登记锚、
    design §4 行数与 `--strict` 复跑，代价高于收益，且本轮定位为
    零上游改动（注：复跑时 `--strict` 出现 2 个跨批次撞号 error，
    与本项无关，见下）。
  - `design.md` §3.3 / §2、§3.6 / §12 / §3.4 | 已签认正文四处与实施态
    不符的措辞 | 属措辞层，不改变 R2 审批对象与已签决策；按 R10 决策档
    仅 R2 清单变更须重签，留 PR 评审期处理（plan.md 已列可后置项）。
  - Windows 实机冒烟、真实内网联调、成功 relaunch 真实镜像路径 |
    未验证事项 | 可后置，已在「未验证事项」如实申报。

> 2026-11-12 追加补记（责任人裁决撞号「本批后移」）：本批登记号现为
> **C172 / C173**（原 C158/C159，与并行批次 `skills-aixcoding-dirs`
> 撞号）。上列「未修项」属本轮新增的评审结论节，其登记锚引用已同步为
> 现行值；下方「Block 判定条目」「已核实的正确性要点」「请求」等
> **已签认正文**及各历史快照中的 C158/C159 一律保留原样，按 R10 不
> 改写。`--strict` 由 FAILED（2 个 duplicate id）恢复为
> `check OK — 116 / 161 / 19 design(s) / 7 retired / 0 warning`，
> 证据见 verification.md「责任人裁决：本批后移」。`design.md` 的 R2
> 清单未变，本次不重签；责任人 2026-11-12 明确裁决**不重签**。

## Block 判定条目（有任何一条为 block 即不得请求签认）

- **R1/R2**：上游改动＝design §4 清单（修订六后仅 app.py 一处 +4 行 C158；
  修订十四新增 pyproject.toml 一行 +3 行 C159，经责任人 2026-11-12 裁决批准）
  ＋ config 两文件为 aixcoding 树内（非上游）。**无清单外上游文件**；
  `check_r2_diff.py --base HEAD` 与 `check_r3_markers.py --base HEAD` 实跑 OK。
  R2 缩减（修订六）与扩充（修订十四）均已落修订记录——**须重签，见下**。
  → 无 block，附待办。
  > 2026-11-12 独立评审补记（记录档追加，不触发重签）：本行摘要漏列
  > design §4 第 2 行的 `tests/architecture/trajectory_wait_manifest.json`
  > （生成产物刷新 +7 行，JSON 无法携带注释故免 marker）。R2 清单实为
  > **3 个上游文件**：app.py（+4，C158）、trajectory_wait_manifest.json
  > （+7）、pyproject.toml（+3，C159）；实测 `git diff --stat` 为
  > `3 files changed, 14 insertions(+)`，与 `check_r2_diff` /
  > `check_r3_markers` 结论一致，无合规缺口，仅本行措辞不全。
  > 另：本行「须重签」为 11-11 快照，design 与 self-review 头部均已
  > 「已确认 / 2026-11-12」，`check_docs --closure` OK，已闭环。
- **R3**：marker 单行英文、指向批次文档（`aixcoding/docs/batches/auto-update`）。→ 无 block。
- **R4**：新文件全部落 aixcoding 目录（`src/chrys/service/aixcoding/update/`、
  `src/chrys/app/aixcoding/update/`、`aixcoding/tests/auto_update/`）。→ 无 block。
- **R5**：无清单外顺手改动；git status 干净面＝design 预告面。→ 无 block。
- **R6**：全部新代码带 docstring（模块级含设计引用；关键函数含行为契约）。→ 无 block。
- **R7**：上游测试零红面（Smart Test 结果见 verification.md 补录；gate 三重豁免
  设计保证 TUI 测试不触发真实请求）。→ 待 Smart Test 定稿（非 block 预期）。
- **R8**：verification.md 逐条附命令与结果。→ 无 block。
- **R9**：tier 落位＝service（client：httpx/config/platform）与 app（flow/dialog/
  runner/commands：TUI 与进程编排），依赖方向全部下行或同层。→ 无 block。
- **R10**：本文件由 AI 起草、责任人签认；design 已由责任人签认（2026-11-11），
  修订六后**须重签**。→ 无 block，附待办。
- **R11**：零新依赖（httpx/pytest 既有；shlex/subprocess 标准库）。→ 无 block。
- **R12**：0.28 资产迁移重审完成（design §6 六行对照表）；配置换血至 ADR-0022；
  测试迁 `aixcoding/tests/`。→ 无 block。
- **R13**：责任人 2026-11-12 裁决方案①——原 5 处散落豁免
  （RUF001 文件级 ×3 + S603 行内 ×2）**全数删除**，改 `pyproject.toml`
  单条 `"src/chrys/app/aixcoding/update/*" = ["RUF001", "S603"]`，就地 R3
  marker 注释含理由与批准指向（catalog-auth-gating 已签先例同构）。豁免
  条目 5→1；C159 已登记，`--strict` 111/152/0 对账通过。批准落盘＝
  本文件修订三 + design 修订十四 + `check_r2_diff` OK。→ **block 解除**。
  > 2026-11-12 独立评审补记（记录档追加，不触发重签）：本批 R13 豁免
  > 实为 **2 类**，本行只汇总了 lint 一类：① ②类 ruff 豁免——上文
  > `pyproject.toml` 单条目录级条目（C159）；② ③类测试豁免——
  > `aixcoding/tests/auto_update/test_runner.py` 的平台 skipif
  > （非 Windows 跳过 Windows 命令构造断言、POSIX 侧同构反向 skipif），
  > 理由＝被测 `cmd /c` / `sh` 序列依赖真实平台 console 语义，批准
  > 指向＝design.md 签认（design §10、test-plan「平台豁免」）。
  > PR 变更导览「新增豁免清单」须列 **2 条**而非 1 条（plan.md 已同步）。

## 已核实的正确性要点（抽查描述）

- D2 双临时文件语义与责任人三轮裁决一致：wrapper 唯一文件操作＝失败追加一行
  （test_runner 命令串断言"零删除"）；flow 按"标记今日 → 全天不检查 / 计数不跨日 /
  ≥3 建标记删计数"次序判定（test_flow 三闸各自独立用例）。
- 强更框仅"立即更新"且 Esc/backdrop 不可关（test_dialog 实测 press escape 后
  answers 为空、screen 未变）。
- 检测地址与镜像根同源（test_client/test_runner：`[update].base_url` 覆盖时
  两端整体移动；auth 主机 drift 钉死）。
- 会话恢复：`_start_update` 经 `screen.chat_session_id` 取当前会话传 `-s`
  （test_confirm 断言 sess-1）。
- 退出-更新-重启次序：e2e 用例以短命子进程模拟 TUI，断言 wrapper 在父进程
  存活期零动作、终止后执行、成功重启、失败计数且不重启。
- 首次人工冒烟新增核实（2026-11-11，design 修订八～十三）：
  - wrapper 弃 `curl | bash` 管道，改"先下载到临时文件再执行"——curl 404
    不再伪装成功重启，两平台同修（test_runner 含下载失败回归用例）；
  - "立即更新"在真实 ChrysApp 上 0.3s 内自动退出、wrapper 失败分支追加
    计数且不重启（debug.log 与责任人终端实测）；
  - 跳过通知指向 `update-skip-today`（原误指已消费的 `update-failures`，
    测试断言点名标记文件）；
  - 弹框键盘：埋点证明 Tab 焦点循环正常，根因是启动加载框压栈 + App
    flat 按钮焦点标记不可见 + DEFAULT_CSS 输给 chrys.tcss——最终以两阶段
    等待 + `DescendantFocus/Blur` 内联主变体实心高亮闭环，责任人确认样式
    与时机（修订十三）均正常；
  - "下次提醒"语义：不写 `asked_at`、每次启动再弹（test_should_ask_rules
    与手工复测一致）。
- R13 集中化（修订十四，2026-11-12）：`ruff check --no-fix` /
  `format --check` 全绿；`ruff check --select RUF001,S603 --ignore-noqa`
  复核 **0 处**（改动前同命令 9 处：7 RUF001 + 2 S603），证明豁免来自
  配置级 `per-file-ignores` 而非散落 noqa；`--strict` 111/152/0、
  R2/R3 两门 OK。改动仅 lint 配置与注释，无行为变更。

## 未验证事项（如实申报）

- Windows wrapper 为静态构造（PowerShell 序列），未在 Windows 实机跑过
  （test-plan 冒烟 8 待做，Windows CI 会跑命令串断言）。
- 真实内网环境全链路（后端未就绪，责任人称环境属预期）。
- 成功 relaunch（安装脚本真成功后的会话恢复）只在 file:// e2e 与命令串
  断言层覆盖；真实镜像成功路径未实测（mock 恒 404）。
- 最终态 Smart Test（全量门禁）未跑完：实施期首轮 23234 passed / 2 个
  `tzset` 环境性 error（与本批无关），冒烟修订后（含修订十四）仅跑
  auto_update 套件与独立门禁；定稿前需按最终 paths 复跑一次。
  > 2026-11-12 补记（记录档追加，不触发重签）：已按最终 paths 跑完，
  > 因 `pyproject.toml` 升级为全量 `--full`——定制 697 passed 47 skipped、
  > 上游 38096 passed 143 skipped + 同样 2 个 `tzset` 环境性 error、
  > architecture 补跑 1251 passed 1 deselected。三分类判定不变（上游
  > `test_usage_report.py` 的 `time.tzset()` 在 darwin 无该 API，本批零
  > 触碰）。证据见 verification.md「最终态 Smart Test」，**本项闭环**。
- `test_state.py::test_is_today_uses_the_local_calendar_day` 在
  `00:00–01:00`（本地 CST）会因"一小时前仍同一天"的断言失败：
  `2026-11-12 00:11 CST` 实跑 1 failed / 63 passed，`TZ=UTC` 复跑同一
  套件 64 passed。`state.py` 与该测试文件本轮零改动，判定为**既有跨午夜
  时钟边界缺陷**，与 R13 集中化无关；是否单开微改动修该断言待责任人裁定
  （本轮按 R5 未扩大改动范围）。
  > 2026-11-12 补记（记录档追加，不触发重签）：责任人核实该用例系本批次
  > 新增后裁定修复，修订十五已固定当天中午；本地 `00:26 CST` 与 UTC /
  > 纽约 / Kiritimati 三个时区均 64 passed，本项**闭环**。证据见
  > verification.md「修订十五机器验证」。

## 未验证 / 待裁决事项（评审处置复跑时新增，如实申报）

> 本节为 2026-11-12 评审处置复跑时的**历史快照**，下方原文按 R10
> 不改写；撞号事项已由责任人裁决并闭环，见本节末尾补记。

- **跨批次登记号撞号（本轮复跑新发现，非本批引入）**：并行批次
  `skills-aixcoding-dirs`（已 tracked，他人工作树）`design.md:243-244`
  占了 C158 / C159-C160；本批 `design.md:102` 以 C157 为高水位同样从
  C158 起编，故 `gen_customizations.py --strict` 报 2 个 duplicate id。
  本批评审处置前 `--strict` 111/152/0 全绿；本轮对 `design.md` /
  `pyproject.toml` / 他人文件均零改动。按 R6 与 ADR-0012，编号后移属
  免判定清单外动作（改动已签认 design 正文、需重签、影响全批引用），
  **已停下未擅自处置**，待责任人裁决哪一批后移。证据与命令输出见
  verification.md「独立第二 AI 评审处置」。

> 2026-11-12 补记（责任人裁决「本批后移」＋授权，记录档追加，不触发
> 重签）：上条「待裁决」**已闭环**。责任人明确由本批后移编号；实测
> 当前活跃登记最大 C166、C167-C171 已备案撤销且不复用，故取
> **C172 / C173**（原 C158/C159）。改动落点：`design.md`（§4 R2 表、
> §7 登记表、§12 回滚、§0 前置事实 9 补记、头部修订（十六））、
> `plan.md`、`self-review.md`、`verification.md`、`test-plan.md`
> 与 `src/chrys/app/aixcoding/update/runner.py:123` 注释；
> **未触碰他人批次任何文件**，R2 上游 3 个文件及其行数零改动。
> `--strict` 恢复 `check OK — 116 / 161 / 19 design(s) / 7 retired /
> 0 warning`。R2 清单未变，按 DEVELOPMENT §4.1 判定不触发重签；
> 责任人 2026-11-12 明确裁决**不重签**。证据与最终门禁复跑见
> verification.md「责任人裁决：本批后移」。

## 请求

请责任人：① R13 已裁定并落地（2026-11-12），本人重签 design.md 头部签认
字段（R2 清单变更＝修订六缩减 + 修订十四新增 pyproject.toml；头部字段 AI
不得代填）；② 复核 design 正文与实施态的几处表述差（§3.3 i18n 文案、
§2/§3.6 tier 表落点、§12 locales 回滚、§3.4 Windows 管道措辞）；
③ 签认本文件（状态 草案 → 已确认，本人编辑）；④ 确认 Windows 实机冒烟
与真实内网联调的排期（可后置）；⑤ 批准后执行最终态 Smart Test 与 PR。

> 2026-11-12 独立评审补记（记录档追加，不触发重签；原文保留为历史快照）：
> ① design 头部已由责任人重签落盘「已确认 / 2026-11-12」；③ 本文件
> 头部已「已确认 / 2026-11-12」（且本节之上的评审结论节已补齐双 AI
> 标识）；⑤ 最终态 Smart Test 已跑完，见 verification.md「最终态 Smart
> Test」与「独立评审处置」。② design 正文四处措辞差、④ Windows 实机与
> 真实内网联调仍为可后置项（见 plan.md 待办），⑤ 的 PR 尚未提交。
>
> 2026-11-19 内网实测修复补记（记录档追加，R10 不触发重签；原文保留为
> 历史快照）：PR #137（`fix/auto-update-restart`，c0d12395 + 2aa88439 +
> 两轮评审处置）自查——零上游接触面（check_r2_diff upstream_changed=0），
> R11 零新增依赖（osascript / Start-Process 均为字符串拼接）。两轮评审
> findings 的逐条处置与验证证据见 design 修订（二十）处置补记与
> verification.md「2026-11-19 内网实测修复轮」。已知未闭环：Windows 实机
> 冒烟、真实内网新窗口联调待发版复验；上游 scroll flaky 与 cd 重写线红项
> 非本批范围。
>
> 2026-12-03 更新流程整体改造补记（记录档追加，R10 不触发重签；修订二十
> 之前的历史快照均保留）：按责任人 2026-12-03 三条消息定稿实施 design
> 修订（二十一）。自查要点——
> - **改动面**：`app/aixcoding/update/{flow,dialog,runner,__init__}.py`、
>   `service/aixcoding/update/{client,state}.py`、删除
>   `app/aixcoding/update/commands.py`、`aixcoding/mock/update/server.py`、
>   `aixcoding/tests/auto_update/` 五件、批次六文档。全部 aixcoding 树内；
>   R2 上游 3 文件零改动（check_r2_diff --base HEAD：upstream_changed=0）；
> - **自查发现并已修**：① wrapper sha 校验块原无条件生成（空摘要也输出
>   shasum 行）→ 改按需生成，POSIX/Windows 同构；② `_flow` 草稿期曾将
>   弹窗推送内联 → 恢复 `_ask_confirm/_ask_ready` 测试接缝（对齐既有
>   board 夹具形态）；③ Windows 重启保持在 try/catch 之外（F6 结论，
>   形态断言 `script.rstrip().endswith(relaunch)` 钉住）；
> - **D2 语义核验**：下载/校验失败不计 tally（test_flow 两用例钉住），
>   wrapper 失败仍唯一追加一行、零删除 flow 状态文件（形态断言保留）；
> - **风险留档**：就绪弹窗确认后 TUI 立即退出，无未保存工作保护（责任人
>   「这里只有确认」明示接受，同强更口径）；下载无总超时上界（挂起时
>   TUI 可用、daemon 线程随退出丢弃）；`unzip` 缺失的 Linux 上 zip 包
>   会走失败分支（mock/真实分发对 POSIX 默认发 tar.gz）；
> - 门禁 2026-12-03：ruff check/format 过、auto_update 86 passed、
>   ty 三平台过、`--strict` 130/205/22/24/0、check_docs OK、
>   check_r2_diff OK；本地全链路演示实跑通过（见 verification.md
>   「2026-12-03 修订二十一实施」）。
>
> 2026-12-04 Windows「驱动器不存在」处置补记（记录档追加，R10 不触发
> 重签；修订二十一快照保留）：责任人提交问题记录（未入库，原文见其
> 2026-12-04 消息）并裁决按 §7 建议修复。AI 先核查：D1-D4 在修订二十
> 一现行代码中仍成立（D1 实际危害因 `is_file()` 探测前置而弱化为死
> 条目）、D5 已随 install_url 退役消除。实施自查要点——
> - **探测逻辑两处成对**：`shutil.which` 对失效盘条目返回 None（os.access
>   不抛），故 Python 侧 build 时已滤掉死 PATH；wrapper 侧校验兜的是
>   「build 后盘才失效」的窗口期（可移动盘拔出），两层语义互补、非冗余；
> - **`_ps_quote` 单引号字面量 + 显式命名参数**使截图 `,D` 类畸形插值
>   来源在现行脚本中不存在（该报错属旧版，无需再修）；
> - 修复仅触碰 `runner.py` 与 `test_runner.py`；测试 +4（snippet 校验、
>   fallback 目录、安装目录优先、记账形态），sh -n 语法回归继续覆盖
>   修改后的 POSIX fail 行。
> 门禁 2026-12-04：auto_update 90 passed、ruff/format 过、ty 三平台过、
> `--strict` 130/205/22/24/0、check_docs OK、check_r2_diff OK
> （upstream_changed=0）。遗留：Windows 实机按问题记录 §8 复现验收。
>
> 2026-12-04 评审意见处置补记（P1-P6，记录档追加，R10 不触发重签）：
> 自查确认的关键点——
> - **P1 根因是门禁清单缺口**：`aixcoding/tests/mock` 从未进过本批门禁
>   命令，mock 契约测试红项因此两轮漏网。本次起该目录随批全量跑，
>   verification.md 清单同步，后续评审以此为验收基线；
> - **P2 是真实可利用面**：手动复核 `Path("/a")/"updates"/"/abs"` →
>   `/abs`（pathlib 丢弃前缀），叠加 `mkdir(parents=True)` 与
>   `_drop_package` 的 unlink+rmdir 构成界外写/删；修复后应答侧与请求侧
>   同严格度，脏应答静默跳过（fail-safe 不破）；
> - **P5 顺序调整**：POSIX 由 `case` 前置改 `ok` 门控，`sh -n` 语法回归
>   与 e2e 五路径继续覆盖；
> - **P3 非代码缺陷**：摘要字段在后端契约中可选，属风险裁决——
>   已在 design 修订二十三③与 plan.md 待办登记，**待责任人裁决**，
>   未在本轮擅自加硬性校验（拒绝无摘要应答会阻断真实更新链路）。
> 门禁 2026-12-04：auto_update + mock 182 passed 2 skipped、ruff/format、
> ty 三平台、`--strict`、check_docs、check_r2_diff 全过。
>
> 2026-12-04 修订二十四补记（`artifact.sha256` 退役，记录档追加）：
> 责任人裁决「真实接口没看到返回，去掉吧」。自查要点——
> - **删除面**：`AppUpdate.sha256` 与其解析、flow 校验分支/`_sha256_matches`/
>   `_drop_package`/校验失败文案、runner `expected_sha256` 参数与两平台
>   复验块、mock 的 manifest 摘要/`artifact_sha256` 旋钮/`fake_package_digest`；
>   `_drop_package` 的唯一调用方就是校验失败分支，随之一并删除（不留死代码）；
> - **保留面（防误删）**：P2 的 `_is_strict_semver`/`_is_http_url` 应答校验、
>   修订二十二的记账健壮化与重启校验/回退、假包路由（下载演练仍需）；
>   复核确认路径注入防线不依赖摘要、未被连带删除；
> - **文档链**：修订二十一/二十三中关于摘要的历史描述保留（R10 追加语义），
>   修订二十四说明退役与残余风险接受，manual-testing 导览同步指向修订二十四；
> - **残余风险**：明文下载 + 零内容校验，责任人明示接受，登记 design 修订
>   二十四与 verification.md。
> 门禁 2026-12-04：auto_update + mock 174 passed 2 skipped（−8 摘要用例）、
> ruff/format、ty 三平台、`--strict`、check_docs、check_r2_diff 全过；
> 本地全链路演示去摘要后实跑通过。
>
> 2026-12-04 第二轮评审 N1/N2 补记（记录档追加，R10 不触发重签；评审
> 结论为可直接提交，两项低优先级顺手关闭）：自查要点——
> - **N1**：静默分支只存在于缓存回退（`download_url` 恒空）——`_notify` 用
>   新文案而非复用下载失败文案，区分「没有地址」与「下载出错」两种成因；
>   用例同时钉住「不下载、不进就绪框、不启动安装」三条不变量，防止将来
>   有人把回退路径接上假下载；
> - **N2**：保留名与 `_PACKAGE_META_NAME` 常量绑定（不是字面量 `package.json`），
>   元数据文件名若变更不会重新引入碰撞；用例同时覆盖 `.`/`..`/空名回归。
> 门禁 2026-12-04：auto_update + mock 176 passed 2 skipped、其余全过。
>
> 2026-12-07 修订三十二补记（失败闸退役 / 统一跳过判定 / 可见日志，
> 记录档追加，R10 不触发重签）：自查要点——
> - **删除面完整**：`update-failures` / `update-skip-today` / 阈值门在 flow 与
>   wrapper 两侧同时消失（POSIX 与 Windows 脚本都没留下写入点），残留文件
>   "不读不删、完全惰性"；`test_flow.py` 的 `test_download_failure_notifies_and_never_tallies`
>   钉住"失败不计失败"的不变量；
> - **跳过判定只留一条**：新鲜 200 与缓存回退共用 `_should_ask`，修掉"新鲜
>   应答不比对 `skipped_version`、每天重复弹框"的旧缺陷；`forceUpgrade` 优先于
>   skip（责任人同日更正裁决），`test_force_upgrade_overrides_a_skip` 锁定；
> - **日志只在主通道加行**：请求行每次必有、结果行只覆盖 200/204/304，失败为
>   请求行 + WARNING；body/headers 仍只在 detail 卷——避免把敏感体抬进主日志；
> - **SOURCE 门不动**：源码 checkout 仍需 `AIXCODING_UPDATE_FORCE=1`。曾拟放开
>   该门的方案**已撤回、未落代码**，且与本批修订号无关（verification.md
>   2026-12-07 节已更正编号口径）。
>
> 2026-12-07 修订三十三补记（原生安装器，记录档追加，R10 不触发重签）：
> 自查要点——
> - **"谁负责安装"这一层彻底让出**：wrapper 只做"等父进程 → 模拟双击"，不再
>   解压、不再执行包内 install、不回显 install 日志、不判成败、不重启；因此
>   删除了 `relaunch_argv` / 两平台 relaunch snippet / fallback 目录探测 /
>   `install_log_path` / `-s` 会话恢复，`commands.py` 早在修订二十一并已退役；
> - **校验位置**：`_package_problem` 放在 `.part` → 正式名 `replace` **之后**，
>   保证只有"完整下载且形态正确"的文件才会被记录/启动；失败必删文件，避免
>   下次启动把坏包当缓存；
> - **失败可自救**：安装器启动失败打印"无法启动安装程序 / 安装包：路径 /
>   条件式提示"三行并以非 0 退出，用户可双击提示路径；spawn 失败则**不退出**
>   应用（`start_update_and_exit` 返回 False）；
> - **文案与行为一致**：就绪弹框明确"向导可能提示管理员权限或未知发布者，
>   安装完成后重新打开"，不再承诺自动重启；`GC` 留给用户的只有"重开"；
> - **平台面**：Windows 只断命令串（真实 console 手工冒烟 8），POSIX 侧
>   `sh -n` 语法回归覆盖生成脚本；`_ps_quote`/`shlex.quote` 两平台对称；
> - **R13 不变**：豁免仍 2 类，无新增；零上游文件、R2 清单未变、零登记号。
>
> 2026-12-07 修订三十四补记（所有平台统一 zip，记录档追加，R10 不触发重签）：
> 自查要点——
> - **解压放在客户端、下载线程内**：`_unpack_installer` 与下载同处 daemon
>   线程，事件循环不阻塞；wrapper 不引入任何宿主解压工具（`unzip`/
>   `Expand-Archive`/`tar` 依赖归零），Windows/macOS/Linux 行为同构；
> - **zip-slip 防线**：绝对路径、盘符、`..`、symlink 成员一律拒绝，失败清空
>   `unpacked/` 并按下载失败处置；用例同时断言"不留残迹"；
> - **复用同校验**：每次启动重跑 `_package_problem` 并核对 `installer` 文件，
>   坏缓存（含修订 32 遗留 `.tar.gz`、旧 Windows `aixcoding-cli.exe` 归档）连同
>   `package.json` 一起删除，堵住"缓存绕过校验"；
> - **自查发现的跨模块契约坑**：mock 假包初版用 `ZIP_DEFLATED`，4 KiB 零字节被
>   压到 219 字节、低于客户端 1024 字节下限——端到端演练根本走不到解压；改
>   `ZIP_STORED` 并加"mock 字节直接喂 `_package_problem`"的跨模块断言，防复发；
> - **反斜杠元数据**：`_find_ready_package` 改为用规范化成员拼接、`installer`
>   落盘 `as_posix()`，消除跨平台共享 config dir 的良性未命中；
> - **无摘要不变**：明文 HTTP + 零内容校验的残余风险沿用修订二十四接受口径，
>   真实性交给平台签名；
> - **文档链**：本轮起 requirements / test-plan / manual-testing / verification /
>   self-review / plan 六件随修订 33/34 同步（此前仅 design.md 与 mock README，
>   系责任人当轮指示，非漏改）。
> 门禁 2026-12-07：auto_update 92 passed；auto_update + mock + logging_coverage
> **208 passed, 2 skipped**；ruff/format 全绿、ty 三平台全绿、`--strict`、
> `check_docs --closure`、Smart Test（改动路径）PASSED（tests 13795 / 9 skipped、
> architecture 325）。
>
> 2026-12-09 补记（PR #166 两轮评审处置，design 修订三十五；记录档追加，R10 不触发重签）：
> 自查要点——
> - **零上游文件、R2 清单未变、零登记号**：改动限于 `service/aixcoding/update/`、
>   `app/aixcoding/update/` 与本批测试、文档；
> - **B1/B3**：204 与检查失败分离为 `CheckOutcome` 四态；「安装完成后自动打开」按责任人
>   裁决撤销（当前形态不可达），不写成延期项；
> - **N1**：中途把 wrapper 文案改成英文违反 ADR-0010，已撤销并恢复中文，
>   `test_wrapper_messages_are_chinese` 钉住；
> - **N2**：wrapper 被系统策略拦截时不得再出现"程序已关、安装器没出现"——改为启动握手，
>   报到后才退出（修订三十五⑭）；
> - **N3/N4**：`$ProgressPreference` 置于脚本首行；缺包 / 启动失败报告合并为单次写入并
>   统一走 stderr；
> - **F3**：明文 HTTP + 零内容校验 + 执行 OS 安装器已重新示险并由责任人接受（修订三十五⑩），
>   §8 已追加补记；
> - **平台面**：Windows 脚本只在 CI 做解码后的结构断言；评审方曾在代码页 936 真机实测
>   ⑬ 形态通过，⑭ 的握手与 CLIXML 两项尚无真机证据（开发机无 `pwsh`）；
> - **R13 ③ 类新增 1 条测试豁免**：`test_runner.py` 的 `_NEEDS_POWERSHELL`
>   （`skipif(not WIN32)`），用于真 PowerShell 5.1 的两条 e2e（握手、stderr 无
>   `#< CLIXML`）；责任人 2026-12-09 批准，理由与已尝试的正当路径见 design 修订三十五⑭，
>   就地注释留痕于该标记定义处。本批豁免清单由 2 条增至 3 条（R13 ② / ③ 两类不变）。
> 门禁 2026-12-09（修订三十五⑭ 后复跑，macOS）：auto_update + mock + logging_coverage
> **223 passed, 4 skipped**（新增的两条 Windows-only 用例在 macOS 上跳过）；ruff check /
> format 全绿、ty 三平台全绿。
>
> 2026-12-22 修订三十六补记（直接下发原生安装包、移除 zip 解压；记录档追加，R10 不触发重签）：
> 自查要点——
> - **零上游文件、R2 清单未变、零登记号、零新增豁免**：改动限于
>   `app/aixcoding/update/`、`aixcoding/mock/update/`、本批测试与文档；
> - **直接安装包校验**：按后缀匹配容器 magic，拒绝旧 zip/tar.gz 与 `aixcoding-cli.exe`；
>   校验在 `.part` → 正式名替换之后，失败必删文件；
> - **残留清理**：`_drop_cached_package` 继续删除旧版本 `unpacked/` 目录，旧 zip 缓存
>   因验证失败被淘汰；`package.json` 只记录 `package`，移除 `installer` 字段；
> - **平台面不变**：runner 的 macOS `open` / Linux `xdg-open` / Windows
>   `Start-Process`、等待父进程退出、启动握手与中文文案保持原逻辑；
> - **文档链**：requirements / test-plan / manual-testing / verification / self-review /
>   plan 与本修订同步；mock README 同步；
> 门禁 2026-12-22：auto_update + mock + logging_coverage **186 passed, 2 skipped**；
> ruff check/format、ty 目标路径全绿；完整定制套件 1833 passed / 49 skipped /
> 6 failed（仅本机缺 `sha256sum` 的 telemetry 用例，与本批无关）。
>
> 2026-12-22（修订三十七）PR #195 Peer Review B1/B2 修复补记（记录档追加，R10 不触发
> 重签）：
> - **B1（confirm blocker）**：部分响应（HTTP 206/`Content-Range`、`Content-Length` 不符）
>   原可写入并被登记；缓存截短后长度不核对，>1 KiB 且头有效仍被复用。修复：下载拒绝
>   部分/截短响应并清理 `.part`；元数据记录实际落盘 `size`；复用 `_cache_problem` 核对
>   `size`（缺失或不等删包、元数据与遗留 `unpacked/` 后重下）。补测 206、截短正文、
>   >1 KiB 截短缓存、无 `size` 旧元数据与重下成功。
> - **B2（confirm blocker）**：后缀白名单为全平台并集，Windows 可接受并复用 Linux
>   `.deb`（manifest 缺 `artifact.platform`）。修复：平台判定改用 `get_platform().os_name`；
>   集中维护每平台允许后缀与兜底后缀；下载校验与缓存复用共用当前平台白名单（未知平台
>   fail closed）。补测平台参数化正反、跨平台下载/缓存拒绝与 Windows 纠正 URL 后清错
>   缓存重下。
> - **文档链**：design 修订三十七；requirements / test-plan / manual-testing /
>   verification / self-review / plan 同步；mock 与 runner 无需改动。
> - **门禁**：auto_update + mock + logging_coverage **197 passed, 2 skipped**；ruff
>   check/format、ty 三平台（darwin/linux/win32）全绿；零上游文件、R2 清单未变、零
>   登记号、零新增豁免、不重签。
>
> 2026-12-22（修订三十八）PR #195 独立复审 N1/N2 及 N3–N8 处置补记（记录档追加，R10
> 不触发重签）：
> - **评审 AI 标识**：评审 AI：CodeBuddy / GLM5.3；开发 AI：Deepseek-V4.1-Flash。
>   头部 Deepseek-V4-Pro 为 2026-11-12 首轮双 AI 自审的评审 AI，不变。
> - **N1（blocker）**：下载固定 `Accept-Encoding: identity`，避免 httpx 解码后字节与
>   编码态 `Content-Length` 比较在 gzip 协商下永久误拒；新增 `httpx.MockTransport`
>   gzip 协商用例；澄清 `Content-Length` 防护边界。
> - **N2（major）**：mock 补 `.msi`/`.rpm` 假字节；runner 补 `.msi` `Start-Process` 与
>   `.rpm` `xdg-open` 断言；real shell-association 启动列为已知限制。
> - **N3/N4/N8 勘误**：三十六② 常量名/键名与 `_UNPACKED_DIR_NAME` 改名为
>   `_LEGACY_UNPACKED_DIR_NAME` 已澄清；未知平台主闸门归因 `client._PLATFORMS`，flow
>   空集仅为防御；移除 `sys.platform` 仅指 flow（runner/client 保留）并补交叉注释。
> - **N5/N6/N7**：同名目录阻塞清理后重试；测试 fake `httpx.Headers` 与小写
>   `content-range`；autouse 默认目录改 `tmp_path`。
> - **门禁**：auto_update + mock + logging_coverage **206 passed, 2 skipped**；ruff/
>   format、ty 三平台全绿；零上游文件、R2 清单未变、零登记号、零新增豁免、不重签。
>
> 2026-12-22（修订三十九）PR #195 第二轮评审 B3 修复补记（记录档追加，R10 不触发重签）：
> - **B3（confirm blocker）**：`Accept-Encoding: identity` 不能约束不遵守协商的网关；
>   完整 gzip 200 时解码后 `written` 与编码态 `Content-Length` 不一致会永久误拒。修复：
>   传输长度用 `response.num_bytes_downloaded`（原始传输字节）核对；落盘内容与元数据
>   `size` 仍取解码后实际写入字节；identity 请求头保留为偏好而非正确性前提。
> - **测试**：新增 `test_complete_streamed_installer_is_ready_and_reused`
>   （`httpx.ByteStream` + `MockTransport`，identity/gzip 参数化，覆盖首次就绪/内容一致/
>   `size=8192`/二次复用不再请求）；N1 协商用例改用 `ByteStream`，与真实 HTTPX 计数语义一致。
> - **评审 AI 标识**：评审 AI：CodeBuddy / GLM5.3；开发 AI：Deepseek-V4.1-Flash；
>   头部 Deepseek-V4-Pro 为 2026-11-12 首轮双 AI 自审的评审 AI，不变。
> - **门禁**：auto_update + mock + logging_coverage **208 passed, 2 skipped**；ruff/
>   format、ty 三平台全绿；零上游文件、R2 清单未变、零登记号、零新增豁免、不重签。
>
> 2026-12-22（修订四十）PR #195 第三轮评审 B4 修复补记（记录档追加，R10 不触发重签）：
> - **B4（confirm blocker）**：修订三十八 `_replace_partial` 对一般 `OSError` 分支
>   无条件 `_unlink_quietly(target)`；两实例共享 `name.part` 时 A 的源文件被 B 替换
>   后消失，A 恢复替换失败会删除 B 已发布的正式安装包，B 确认后路径失效。修复：
>   每次下载用 `tempfile.mkstemp` 私有 `.part`（失败仅清本任务）；`_replace_partial`
>   仅在同名目录阻塞且源仍存在时清理重试，其余异常上抛并保留既有目标。
> - **测试**：新增并发交错（线程事件）、一般替换失败（`PermissionError` 保留目标）、
>   源临时文件消失保留目标 3 个用例；N5 同名目录用例保留。
> - **评审 AI 标识**：评审 AI：CodeBuddy / GLM5.3；开发 AI：Deepseek-V4.1-Flash；
>   头部 Deepseek-V4-Pro 为 2026-11-12 首轮双 AI 自审的评审 AI，不变。
> - **门禁**：auto_update + mock + logging_coverage **211 passed, 2 skipped**；ruff/
>   format、ty 三平台全绿；零上游文件、R2 清单未变、零登记号、零新增豁免、不重签。
>
> 2026-12-22（评审四，Approve，基线 `ee679c75`）补记：第四轮独立复审确认 N1/N2/
> N3/N4/N5/N6/N7/B3 全部闭环，结论 Approve；提出 5 项不阻塞 nit。处置：nit 1–4 已
> 在本工作区同步——`manual-testing.md` 修订 38 补勘误指向修订 39 真正修复、N1 用例
> docstring 改三十九口径、`_fake_download` docstring 注明仅模拟 identity 且
> `num_bytes_downloaded` 恒等解码长度、`_replace_partial` docstring 补 URL basename
> 为 `unpacked` 时的旧版残留目录说明；nit 5 已按责任人提供的标识填实——评审 AI：
> CodeBuddy / GLM5.3；开发 AI：Deepseek-V4.1-Flash。
