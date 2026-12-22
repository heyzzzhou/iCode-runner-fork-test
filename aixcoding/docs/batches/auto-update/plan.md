# 任务清单：TUI 自动更新流程（auto-update）

## 状态

requirements 五问全裁决、design 签认后实施完成（2026-11-11，A-D 全落地）；
首次人工冒烟引出的修订八～十三已全部落地并复验（wrapper 弃管道、下次提醒
语义、失败提示行、启动窗口两阶段等待、焦点内联高亮、去 30s 硬延迟）——
责任人确认弹框键盘与时机均正常（2026-11-11）。修订十四（R13 集中化，
2026-11-12 责任人裁决方案①）亦已落地：5 处散落 lint 豁免收为
`pyproject.toml` 单条目录级条目，R2 表新增一行、登记 C173；修订十五
（时钟注入）修掉本批新增用例的跨午夜失败。
定稿门禁（2026-11-12）：`verify.py --smart --paths` 因 `pyproject.toml`
升级为全量 `--full` —— 定制 697 passed 47 skipped、上游 38096 passed
143 skipped + 2 个已知 `tzset` 环境性 error（与本批无关）、architecture
守卫补跑 1251 passed 1 deselected；ruff/ty/`--strict` 111/152/0/
`check_docs --closure`/R2/R3 全绿（详见 verification.md「最终态 Smart
Test」）。手工冒烟 1-7 已做，Windows 实机（8）与真实内网联调待做。
〔2026-12-09 补记：Windows 实机（8）已随 design 修订三十五⑫ 经责任人裁决跳过
（无 936 实机），缺口登记为"结构层已覆盖、真实控制台未验证"；真实内网联调仍待做。〕
〔同日再补记：第二轮评审已在代码页 936 真机实测通过（修订三十五⑬）；其后新增的启动握手
与 CLIXML 收口（修订三十五⑭）尚无真机证据。〕
**收尾待办：design 重签与 self-review 签认均已完成（责任人本人
2026-11-12 落盘，头部日期均为 11-12，`check_docs --closure` OK）→ PR**；
Windows 实机与内网联调可后置。
**登记号后移（2026-11-12 责任人裁决「本批后移」）**：并行批次
`skills-aixcoding-dirs` 与本批均从 C158 起编，导致 `--strict` 报 2 个
duplicate id；本批两个登记点已后移为 **C172 / C173**，全库 `--strict`
恢复 `check OK — 116 / 161 / 19 design(s) / 7 retired / 0 warning`。
文中的 111/152/0 保留为历史门禁与「相对基线 +2/+2」口径，差异说明
与最终复跑证据见 verification.md「责任人裁决：本批后移」。
**弹框严格模态（2026-11-12 责任人裁决「按 B 执行」＝design 修订十七）**：
明确不推翻 ADR-0005/0010、**不支持英文**（i18n 例外程序不启动，文案
维持纯中文常量）；两种弹框统一 `dismiss_on_backdrop=False` + Esc noop，
按钮为唯一退出路径。改动仅 `dialog.py` / `test_dialog.py` 与本批
六件文档；零上游文件、R2 清单未变、零登记号、零新增豁免、不重签。
证据见 verification.md「弹框严格模态（修订十七）」。
**local tier 去 `/csas`（2026-11-12 责任人裁决「确认只改 mock」
＋「local 对应的也去掉」＝design 修订十八）**：`client.py`
local base 与本地 mock `API_PREFIX` 两端同步去前缀，路径描述
与 `test_client.py` 夹具/期望同步；冻结路径段、dev/prod 部署
前缀、显式覆盖、镜像根、他人批次与考古快照一律不动。零上游
文件、R2 清单未变、不重签。证据见 verification.md
「local tier 去 /csas（修订十八）」。
**Peer Review 推荐方案 A（2026-11-12 责任人授权「按推荐帮我修改吧」
＝design 修订十九）**：评审基线 `d764f4d5..951f8884`；finding-A 三处
`skipif` reason 改如实口径、finding-C 修 `mirror_root` docstring、
finding-B 在 Windows wrapper 锚定安装脚本 `throw` 约定、finding-D
按建议驳回修复必要性仅留记录；design 追加修订（十九）覆盖六处
已签认正文的历史快照措辞差、§12 现行 R2 三文件与 R13 就地注释
状态（原行按 R10 不改写、不重签）。零上游文件、R2 清单未变、
零登记号、零新增豁免。证据见 verification.md
「Peer Review 推荐方案 A 修复」。

## 待办

- [x] 责任人签认 design.md（R10，2026-11-11）
- [x] 实施 A——service 档：`service/aixcoding/update/{client,state}.py` + config 扩展
- [x] 实施 B——app 档：`app/aixcoding/update/{flow,dialog,runner,commands}.py`
- [x] 实施 C——R2 接线：`app/tui/app.py` marker 行（C172）；i18n 取消（修订六）
- [x] 实施 D——测试五件（test-plan 覆盖矩阵，首轮 57 用例）
- [x] 首轮机器验证：auto_update 57 passed / aixcoding 全量 690 passed 47 skipped /
      `--strict` 110/151/0 / ruff / ty 三平台 / Smart Test（2 个环境性 error）
- [x] 首次人工冒烟 1-5 与修订八～十三的缺陷修复（逐节证据见 verification.md）
- [x] 手工冒烟 6（弹框键盘）、7（弹框时机）：责任人确认样式与时机正常
- [x] 最终态机器验证：auto_update 64 passed / ruff / format / ty（darwin）/
      `--strict` 111/152/0 / R2/R3 两门 OK / `check_docs.py` OK
- [x] 责任人裁定 R13 豁免（2026-11-12，方案①）并落地修订十四：删 3 个
      文件级 RUF001 + 2 个行内 S603，改 pyproject.toml 单条目录级条目；
      design §4 新增一行、§7 登记 C173、strict 预期 111/152/0
- [x] 责任人重签 design.md 头部签认字段（R2 清单变更＝修订六缩减 +
      修订十四新增 pyproject.toml，DEVELOPMENT §4.1；头部日期已由本人
      落盘为 2026-11-12）
- [ ] 责任人在 PR 评审期确认 design 修订（十九）的措辞差覆盖：
      六处历史快照（§3.3 文案走 i18n 与 `on_confirm` 签名、
      §3.3/§9/§13 Esc 与 backdrop 口径、§2/§3.6 tier 表落点、
      §12 locales 回滚条目、§3.4 两平台"绝不使用管道"与
      Windows `IRM | IEX` 实际形态）已按 R10 保留原行、以追加
      修订记录列明现行口径；不影响本批提交
- [x] 责任人签认 self-review.md（R10，头部已落盘「已确认 / 2026-11-12」）
- [ ] Windows 实机冒烟（test-plan 冒烟 8，命令串断言已由 CI 覆盖）
      〔2026-12-09 已随 design 修订三十五⑫ 裁决跳过：无 936 实机；拿到环境后按
      manual-testing 的"缺包 + 假安装"两条路径补测，不需改代码〕
      〔同日补记：第二轮评审已在代码页 936 真机实测通过（修订三十五⑬）；修订三十五⑭
      新增的启动握手与 CLIXML 收口仍待真机复测〕
- [ ] 真实内网全链路联调（后端就绪后，verification.md「待补」）
- [x] 最终态 Smart Test（最终 paths，2026-11-12 跑完）：定制 697 passed /
      上游 38096 passed + 2 个已知 `tzset` 环境性 error / architecture 补跑
      1251 passed；证据见 verification.md「最终态 Smart Test」
- [x] 独立第二 AI 评审（Deepseek-V4-Pro，2026-11-12）：5 项 findings 按
      责任人拍板方案 3 处置——补双 AI 身份与评审结论节，2/3/4 项追加
      补记，第 5 项按 nit 留理由不修；零上游改动、零重签
- [ ] PR：特性分支 → 网页建 PR → peer review（变更导览含「新增豁免清单」
      **3 条**：① C173 `pyproject.toml` 目录级 RUF001/S603 豁免；
      ② `test_runner.py` 平台 skipif 测试豁免，见 design §10；
      ③ `test_runner.py` 真 PowerShell e2e 的 `skipif(not WIN32)`（`_NEEDS_POWERSHELL`），
      责任人 2026-12-09 批准，见 design 修订三十五⑭）
- [x] 责任人裁定 `test_is_today_uses_the_local_calendar_day`（核实系本批次
      新增）→ 修订十五固定当天中午，本地 00:26 CST 与三个时区均 64 passed

- [x] **跨批次登记号撞号已裁决并闭环**（2026-11-12）：责任人裁决
      「本批后移」并授权执行——实测活跃登记最大 C166、C167-C171 已备案
      撤销且不复用，本批由 C158/C159 后移为 **C172/C173**；
      `design.md`（事实源）§4/§7/§12、§0 补记与头部修订（十六），以及
      `plan.md` / `self-review.md` / `verification.md` / `test-plan.md`
      与 `runner.py` 注释同步，`--strict` 恢复 OK；R2 清单未变、不重签。
      证据与最终门禁复跑见 verification.md「责任人裁决：本批后移」。
- [x] **弹框退出通道统一（design 修订十七，2026-11-12 责任人裁决
      「按 B 执行」）**：两种弹框 `dismiss_on_backdrop=False` + Esc noop，
      按钮为唯一退出路径；明确不支持英文、不启动 i18n 例外程序；
      design 追加修订记录、不重签，零上游/零登记号/零新增豁免。
      证据见 verification.md「弹框严格模态（修订十七）」。
- [ ] 普通版本 Esc/点击外部不关的手工冒烟实机复核（修订十七新增口径）
- [x] **local tier 去 `/csas`（design 修订十八，2026-11-12）**：
      `client.py` local base 与本地 mock 路由两端同步去前缀，
      `test_client.py` 夹具/期望与四处路径描述同步；冻结路径段、
      dev/prod、显式覆盖、镜像根、他人批次/考古快照零改动；
      不重签。证据见 verification.md「local tier 去 /csas」。
- [x] **Peer Review 推荐方案 A（design 修订十九，2026-11-12）**：
      finding-A/B/C 修复、finding-D 留记录驳回、design 修订（十九）
      与四件活文档补记；门禁证据见 verification.md
      「Peer Review 推荐方案 A 修复」。零上游、零登记号、
      零新增豁免、不重签。
- [x] **更新流程整体改造（design 修订二十一，2026-12-03 责任人三条
      消息定稿，AI 实施）**：单一安装路径（manifest `artifact.url`
      下载 → 本地包安装）、就绪弹窗（仅确认）、每次启动检查
      （24h 闸退役）、同版本包复用、`AIXCODING_UPDATE_FAKE_INSTALL`
      逃生门、mock 假包路由 + `artifact_sha256` 旋钮、
      `commands.py` 退役删除（修订二十①的 pin 随之消失）；
      五件活文档补记、`manual-testing.md` 加修订二十一导览。
      门禁：auto_update 86 passed / ruff / ty 三平台 / `--strict`
      130/205/22/24/0 / check_docs / check_r2_diff；本地全链路演示
      （mock → 检查 → 下载 → sha 校验 → wrapper 本地包安装 → 重启
      标记 + FAKE_INSTALL 分支）2026-12-03 实跑通过。零上游文件、
      R2 清单未变、零登记号、零新增豁免、不重签。
- [x] **Windows「驱动器不存在」处置（design 修订二十二，2026-12-04
      责任人提交问题记录并裁决「可以」）**：AI 先核查确认 D1-D4 仍存在、
      D5 已随修订二十一并消除；随后实施问题记录 §7 建议——记账健壮化
      （tally/marker `-LiteralPath` + SilentlyContinue + try/catch，POSIX
      fail 行静默化）、`Expand-Archive`/`Get-FileHash` 改 `-LiteralPath`、
      Windows fallback 改 `%LOCALAPPDATA%\chrys\bin`（候选
      `aixcoding-cli.exe`/`chrys.exe`）、relaunch 目标
      `[IO.File]::Exists`/`Get-Command` 校验 + 人话提示回退、Windows
      安装目录优先于 PATH。auto_update 90 passed、门禁全绿；§6 现场
      信息改按 §8 用新 wrapper 复现验收。零上游、零登记号、零新增豁免、
      不重签。证据见 verification.md「2026-12-04 修订二十二处置」。
- [x] **评审意见处置 P1-P6（design 修订二十三，2026-12-04）**：P1 修
      mock 契约测试两处红断言（并补两条专项）+ 门禁清单纳入
      `aixcoding/tests/mock`；P2 应答 version 复用 `_is_strict_semver`、
      url 限 http(s)、补三条脏应答用例；P4 fake 分支 mkdir 加引号；
      P5 摘要复验前移（两平台，随修订二十四退役）；P6 结论修正——本项目
      ruff format（py314）会把括号写法反向归一化为 PEP 758 风格，现行形态
      即规范格式，留痕不动（改 formatter 配置需单独裁决）。
      门禁：auto_update + mock 182 passed 2 skipped、ruff/format、ty 三平台、
      `--strict`、check_docs、check_r2_diff 全过。零上游、零登记号、
      零新增豁免、不重签。
- [x] **第二轮评审 N1/N2（design 修订二十五，2026-12-04 顺手关闭）**：
      N1 缓存回退确认后静默 → 新增「暂时无法获取更新包」通知 + flow 用例；
      N2 `_safe_url_basename` 保留名排除 `package.json` + 单元用例。
      门禁：auto_update + mock 176 passed 2 skipped，其余全过。
- [x] **P3 责任人裁决（2026-12-04）**：「这个接口没看到返回，去掉吧」——
      真实后端不下发 `artifact.sha256`，sha256 支持整体退役（design 修订
      二十四）：client/flow/runner/mock/测试五处删除摘要逻辑，P2 的
      version/url 严格校验保留；残余风险（明文下载、零内容校验）已登记为
      责任人明示接受。auto_update + mock 174 passed 2 skipped、门禁全绿、
      本地全链路演示实跑通过。
- [x] **更新包改为原生安装器（design 修订三十三，2026-12-07）**：wrapper 由
      "解压 → 包内 `aixcoding-cli install` → 新窗口重启"改为"等父进程退出 →
      模拟双击启动安装程序"（macOS `open` / Linux `xdg-open` / Windows
      `Start-Process`）；`relaunch_argv`/`install_log_path`/终端探测/`-s` 会话
      恢复整体退役；`clientType` 改 `cli_v2`、artifact 平台/架构不符静默跳过；
      就绪弹框文案改"启动安装程序 + 完成后自行重开"；下载后新增结构性校验。
      `test_runner.py` 按新契约整体重写。门禁：auto_update 85 passed、mock
      87 passed 2 skipped、ruff/format、ty 三平台、Smart Test PASSED。
      零上游、R2 清单未变、零登记号、零新增豁免、不重签。
- [x] **所有平台统一 zip（design 修订三十四，2026-12-07）**：后端 `artifact.url`
      各平台都返回 zip、安装程序在包内。客户端：`_package_problem`（`.zip` +
      ≥1 KiB + `PK\x03\x04` + 包内含 `.exe`/`.msi`/`.pkg`/`.deb`/`.rpm`，排除
      `aixcoding-cli.exe`）、`_unpack_installer`（下载线程解压到 `unpacked/`，
      拒 `..`/盘符/symlink）、复用每次启动再校验（坏缓存连同元数据删除后重下）；
      `package.json` 增 `installer` 字段。评审必修项（logging_coverage 签名、
      缓存绕过校验）与第三轮必修（mock 假包 STORED + 跨模块断言）同轮关闭。
      门禁：208 passed 2 skipped、ruff/format、ty 三平台、`--strict`、
      `check_docs --closure`、Smart Test PASSED。零上游、零登记号、不重签。
- [x] **六件文档同步修订 33/34（2026-12-07）**：requirements（目标/场景/验收/
      Q2-Q4 口径）、test-plan（矩阵 18/19 行重写、夹具与冒烟 3-5 作废）、
      manual-testing（导览、§3.1/§3.3/§4.3/§6 全面改口径）、verification
      （新增两节处置 + 更正「修订三十三被撤回」编号口径）、self-review
      （32/33/34 自查补记）、plan（本条与上两条）。此前仅 design.md 与 mock
      README，系责任人当轮指示，非漏改。
- [x] **直接下发原生安装包（design 修订三十六，2026-12-22）**：后端 `artifact.url`
      不再包 zip，直接为平台安装程序（`.exe`/`.msi`/`.pkg`/`.deb`/`.rpm`）。flow 改为
      直接安装包后缀 + ≥1024 字节 + 容器 magic 校验，下载后直接返回安装程序；删除
      `_unpack_installer`、`_safe_member_path` 等解压链路，保留旧 `unpacked/` 清理；
      `package.json` 移除 `installer` 字段；无文件名兜底按平台带安装包后缀；runner 平台
      启动逻辑不变。mock 默认 URL 直接返回带平台 magic 的安装程序；六件文档与 mock README
      同步。门禁：auto_update + mock + logging_coverage 186 passed / 2 skipped；ruff/
      format、ty 改动路径全绿；零上游、R2 清单未变、零登记号、零新增豁免、不重签。
- [x] **PR #195 Peer Review B1/B2 修复（design 修订三十七，2026-12-22）**：B1 下载拒绝
      非 200/206/`Content-Range` 与 `Content-Length` 不符响应并清理临时文件，元数据记录
      `size`，复用核对长度（缺失/不符删缓存重下）；B2 平台判定改用 `get_platform().os_name`，
      按平台白名单（Windows `.exe`/`.msi`、macOS `.pkg`、Linux `.deb`/`.rpm`）拒绝跨平台
      下载与缓存，纠正 URL 后清错缓存重下。补测 206、Content-Length 截短、>1 KiB 截短
      缓存、无 `size` 旧元数据、跨平台正反与重下成功；文档同步。门禁：auto_update +
      mock + logging_coverage 197 passed / 2 skipped；ruff/format、ty 三平台全绿；零上游、
      R2 清单未变、零登记号、零新增豁免、不重签。
- [x] **PR #195 独立复审 N1/N2 及 N3–N8 处置（design 修订三十八，2026-12-22）**：
      N1 下载固定 `Accept-Encoding: identity` 并补 MockTransport gzip 协商用例；N2 mock
      补 `.msi`/`.rpm` 假字节、runner 补 `.msi`/`.rpm` 启动串断言并记录真实关联启动
      未验证限制；N3/N4/N8 文档勘误与交叉注释；N5 同名目录阻塞清理重试；N6 测试 fake
      用 `httpx.Headers` 并测小写 `content-range`；N7 测试默认目录改 `tmp_path`。
      门禁：auto_update + mock + logging_coverage 206 passed / 2 skipped；ruff/format、
      ty 三平台全绿；零上游、R2 清单未变、零登记号、零新增豁免、不重签。
- [x] **PR #195 第二轮评审 B3 修复（design 修订三十九，2026-12-22）**：`Content-Length`
      改用 `response.num_bytes_downloaded` 原始传输字节核对，落盘与元数据 `size` 保持
      解码后字节；保留 `Accept-Encoding: identity` 作为非正确性前提的请求偏好。新增
      `test_complete_streamed_installer_is_ready_and_reused`（`httpx.ByteStream` +
      `MockTransport`，identity/gzip 参数化，验证就绪、内容一致、`size=8192`、二次复用）；
      N1 用例改用 `ByteStream`。门禁：auto_update + mock + logging_coverage 208 passed /
      2 skipped；ruff/format、ty 三平台全绿；零上游、R2 清单未变、零登记号、零新增豁免、不重签。
- [x] **PR #195 第三轮评审 B4 修复（design 修订四十，2026-12-22）**：下载改用
      `tempfile.mkstemp` 同目录私有 `.part`，失败只清本任务临时文件；`_replace_partial`
      仅在同名目录阻塞时清理并重试，其余替换失败保留既有目标并上抛。补并发交错、一般
      替换失败、源临时文件消失三类用例；N5 同名目录保留。门禁：auto_update + mock +
      logging_coverage 211 passed / 2 skipped；ruff/format、ty 三平台全绿；零上游、
      R2 清单未变、零登记号、零新增豁免、不重签。

## 挂起与备忘

- D2 已定案（责任人方案，2026-11-11 三轮收敛）：双临时文件——①`update-failures`
  计数（wrapper 唯一写方＝失败追加一行，零删除）；②`update-skip-today` 当日跳过
  标记（flow 在计数 ≥3 时创建并删①；存在且今日 → 全天不做更新检查，仅通知；
  明日自动失效；用户删除②重启＝立即重试；计数不跨日）。细则 design §3.2/§3.4/§3.5；
- D4 已定案（2026-11-11，二轮修订**弃域名**）：更新指令与检测地址**同源**——检测
  URL＝base（`[update].base_url` > tier 默认，共享 environment 键、dev/prod 与
  auth/catalog 同主机）+ `api/v2/releases/check`；镜像根＝同一 base 的 origin +
  `/aixcoding/file/aixcoding`（prod 实效 `http://82.187.34.98/aixcoding/file/
  aixcoding`；`[update].base_url` 覆盖时两端整体移动）；catalog 同构，含 drift test；
- 后端就绪状态不可从开发环境验证（本机非生产环境，责任人 2026-11-11 澄清）；
  上线后真实链路验证随后端就绪补充 verification.md；
- `artifact.url` 解析保留不消费（design §3.1）——**〔已被取代〕** 直装通道留后续
  批次的原始备忘；
  > 2026-12-03 补记（修订二十一）：该行已被取代——`artifact.url` 现在是
  > 更新的**唯一安装路径**（下载 → 本地包安装），镜像脚本通道整体退役；
  > 2026-12-07 补记（修订三十四）：包形态改为"所有平台统一 zip，安装程序在
  > 包内"，客户端解压后启动安装程序；
  > 2026-12-22 补记（修订三十六）：包形态改为直接下发原生安装包，不再有 zip
  > 解压步骤，上文修订三十四的 zip 口径已被取代。
- 会话 id 公共访问通道实施时核对（design §9 假设 2），不可得则 relaunch 降级不带 `-s`。
  **〔已退役 2026-12-07（修订 33）〕** relaunch 与会话恢复整体取消，该核对项作废
  （原重复行已删）。
- 2026-11-19 内网实测修复轮：联调手册 `manual-testing.md` 已入库（触发方法、
  接口清单、状态文件、排障速查），实机冒烟与内网复验以该文档为入口；
  证据见 verification.md「2026-11-19 内网实测修复轮」。
