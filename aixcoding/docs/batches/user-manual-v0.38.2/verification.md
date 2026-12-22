# 验证记录：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档：只记录**真实执行过的命令与真实输出**（R7）；没跑过的不写。两轮独立评审（ZCode/GLM-5.4）的复跑证据见桌面《user-manual-v0.38.2-独立评审报告.md》附录 A，本文件与评审报告结论一致（S5/S8 已按评审意见修正为逐字/可复现口径）。

## 2026-12-18 内容验证（docs/user-manual-v0.38.2 分支实施期间）

### 链接与锚点

```
python scripts/check_links.py <改动文件>
结论: PASS（内锚失效 0、第三方外链 0）
```

> 路径更正（2026-12-21 遗留项处置轮）：本文两处 `scripts/check_links.py` 不是仓库脚本，仓库内无此路径；实际是 skill 脚本 `C:\Users\zhaokuo\.zcode\skills\manual-version-update\scripts\check_links.py`（`.codebuddy` 下有同一份拷贝）。

桌面定稿锚点（md2html 渲染 HTML 的真实 id 集合校验，自写 slug 校验器弃用）：

```
HTML id 总数: 458+ | md 锚引用: 256 | 失效: 0
```

### 残留断言（可复现命令）

```
$ git grep -n -I -E "aixcoding-cli-(windows|linux|macos)|-offline\.(tar\.gz|zip)|install\.sh|install\.ps1|AIXCODING_CHANNEL|homepage/#|x86_64|aarch64|setup\.exe" -- aixcoding/manual/
（空，0 处——评审 A6 逐字复跑一致）

$ git grep -n -I -o -E "0\.38\.[0-9]+" -- aixcoding/manual/
仅 en/zh-Hans 的 guides/daily-use/build-info.md 各 5 处，均为 0.38.2
```

### 桌面定稿

```
目录: 20261210\0.38.2更新后\
封面: 版本 v0.38.2 | 修订历史行: 0.38.2 | 0.38.1 残留: 0
管线: md2html → Edge --headless=new 打印 → add_bookmarks（50 条，内置自校验通过）
audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
```

## 2026-12-21 批次落地与门禁（main_aixcoding_cli_0.38.2 分支）

### 提交记录

```
fc46c386 docs(user-manual): 0.38.2 手册更新——安装章按实际发布修正（AIxCoding 包名/下载页新址）、启动章话术简化、构建信息示例同步（zh/en）
5cc1c31f docs(aixcoding): 新建 user-manual-v0.38.2 批次六件套——事后补录（dev-batch 阶段 A）
59fc35df docs(aixcoding): user-manual-v0.38.2 verification/plan 回填真实门禁与自检结果（阶段 B）
c88c3565 docs(aixcoding): user-manual-v0.38.2 design 删第三方依赖申请节（无新依赖按模板删除本节）；含责任人签认（R10 本人编辑）
d9cf0085 docs(user-manual): 启动章切换目录改 /chdir、验证安装段按平台列点（安装位置/删 PATH 提示）、chrys 命令提法清零（zh/en）——签认后增量（评审 R2-1 要求登记，本文件 S8 已更正归属）
e9766633 docs(user-manual): 独立评审修复——Windows 步骤/卸载/启动说明按安装器实际重写（B1/B2/B3）、build-info 三处（S1-S3）、faq 命令绝对路径（R2-4）、升级遮蔽提示（R2-2）、批次文档回填（S5-S8/P1）
55cf5389 docs(user-manual): 遗留项处置——评审 AI 实施、开发 AI 复审：Windows 升级确认框/卸载节/验证句/build-info 示例（F1-F4，zh/en）；批次文档回填（R3-5 陈述更正、脚本路径更正、真实门禁输出、裁决记录）；登记桌面定稿 10 处跨章链接死链已修与门禁补强（user-manual-v0.38.2）
9026e42f docs(aixcoding): user-manual-v0.38.2 第六轮复审通过——开发 AI 复审记录、design 签认意见更新（责任人本人编辑）、plan 待办勾选
```

落地方式：6 文件（`getting-started.md` zh/en、`build-info.md` zh/en、`faq.md` zh/en——faq 为签认后增量，评审 S4/B3 处置）；`settings.md` 两分支已同态（发布分支已改 `session.title.auto=false`），无需落地。

### 文档闭环门禁（closure）

```
$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 42 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs
check_docs: OK
```

签认前曾报 2 个草案错误（design/self-review 状态=草案），责任人 2026-12-21 签认后转绿（评审 A2 逐字一致；S8 的"签认后未回填"已随本文件更新更正）。

### 定制清单门禁（strict）——实测 7 个 error，全部既有问题（S5 已更正为逐字口径）

```
$ uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check FAILED — 7 error(s), 0 warning(s):
  ERROR .github/workflows/cd.yml:33:  marker `AIxCoding skip-ci: macOS runners on the Free plan can queue for over a` has no registration row in any signed-off design.md
  ERROR .github/workflows/cd.yml:146: marker `AIxCoding skip-ci: the ci job is skipped on request; build-wheel below` ...
  ERROR .github/workflows/cd.yml:157: marker `AIxCoding skip-ci: a job whose needs are all skipped is skipped itself, so` ...
  ERROR .github/workflows/cd.yml:206: marker `AIxCoding skip-ci: state the accepted upstream result; the implicit` ...
  ERROR .github/workflows/cd.yml:248: marker `AIxCoding skip-ci: state the accepted upstream results; the implicit` ...
  ERROR .github/workflows/cd.yml:598: marker `AIxCoding skip-ci: ci may be skipped upstream, so this job states which` ...
  ERROR .github/workflows/cd.yml:719: marker `AIxCoding skip-ci: a test run has no tag, so `release` is always skipped` ...
```

归属独立核实（评审 A3：`git blame` 逐行）：33 行来自 6f9df1e1，146/157 来自 7443a84e，206/248/598/719 来自 3b6c94d8——全部为同事 Zhoubin 的 skip_ci 批次（code before design），**不在本批次 diff**（`git diff --stat origin/main_aixcoding_cli_0.38.2..HEAD -- .github/ pyproject.toml uv.lock` 为空）。早期记录"3 个"为转录不实（S5），已更正。已提请转告该批次负责人补 design 登记。

### 定制套件（verify --smart / 全量，S8 补充实况）

```
$ uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q -p no:cacheprovider --basetemp=<独立临时目录>
21 failed, 1963 passed, 74 skipped （评审 A7；基线提交上同样失败）
```

失败文件（telemetry/tools/internal_installer）均不读手册内容；原因为本机环境（缺 Git Bash ucrt64 bash、install.ps1 返回码）与既有不稳定用例，与本批次无关。`verify.py --smart` 的 custom 段 WinError 448 为 pytest 临时目录装入点被 Windows 拒绝遍历（本机环境），upstream 段 passed 且非运行时变更无适用测试。

### 内容门禁（评审复跑与本轮复跑均一致）

```
audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
check_links.py（6 个改动文件 + 桌面定稿）结论: PASS
tests/foundation/test_documentation.py  11 passed
```

## 2026-12-22 第五轮增量复审处置后复验（Codex：P2-1 架构核对放各平台小节、P2-2 引言/验收对齐 5 行）

```
$ python check_links.py <getting-started zh/en>          结论: PASS（各平台核对方法与构建信息链接在位）
$ uv run python aixcoding/tools/check_docs.py --closure  check_docs: OK
（桌面定稿重出：安装章表格 5 行平台条目、各平台小节含核对方法、引言"选择适合系统和处理器架构的安装包"；Codex 独立验证：closure OK / strict 0 error / test_documentation 11 passed / 两页首表各 5 行数据）
```

## 2026-12-22 第四轮增量复审处置后复验（Codex Request changes：P1/P2/界面差异）

```
$ python check_links.py <getting-started zh/en>          结论: PASS（遇阻句新增 [构建信息查询] 链接在位）
$ uv run python aixcoding/tools/check_docs.py --closure  check_docs: OK
（桌面定稿重出：150 页，安装章含图形向导+异常安全处理+uname -m 架构提示；旧版备份 %TEMP%/before-0.38.2-install-restore.pdf）
（独立验证 Codex：closure OK / strict 0 error / test_documentation 11 passed / 双语四条异常路径断言通过）
```

## 2026-12-22 PR #191 基线复验（独立评审 AI Codex + 开发 AI 复跑）

评审 Codex 独立复跑（从本地精确基线 023d5b6b 导出独立目录还原，未切用户分支）：

```
$ uv run python aixcoding/tools/gen_customizations.py --strict
退出 0，164 登记行、251 标记、29 份设计、27 个退役 ID、0 warning
（PR 基线 main@023d5b6b 上 strict 零 error——与发布分支 main_aixcoding_cli_0.38.2 的 7 个 error 区分：7 个 marker 系 skip_ci 批次，不在本 PR diff）

$ uv run python aixcoding/tools/check_docs.py --closure
退出 0，40 ADR、65 design、64 self-review，OK

$ uv run pytest tests/foundation/test_documentation.py -n0 -q --tb=short
退出 0，11 passed in 0.68s

$ uv run python -c "from chrys.foundation.config.settings import Settings; print(Settings.__dataclass_fields__['session_title_auto'].default)"
True（与合并基线代码一致——据此处置 blocker-2：settings 两行回退 true）

$ uv run python - 双语内容断言
每种语言 6 种平台架构组合、2 个 64 位示例哈希、无 0.38.1 残留；相对 Markdown 目标文件中文 13 处、英文 17 处全部存在
```

GitHub Actions（PR #191）：Customization aggregation gate、govern、upstream aggregation gate 均成功；ci、Custom tests、Guard hooks 跳过（纯文档批次，按需域未触碰）。已知残余：strict 7 error 属发布分支 skip_ci 批次（不属本 PR）；升级排查句已补 `command -v aixcoding-cli`（评审 T3 建议）。

## 2026-12-21 评审修复轮（B1/B2/B3/S1-S3/R2-2/R2-4 + 第四轮 R3-1/R3-2 处置后，真实输出）

```
$ python scripts/check_links.py aixcoding/manual/zh-Hans/guides/daily-use/build-info.md aixcoding/manual/en/guides/daily-use/build-info.md
结论: PASS

$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 42 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs
check_docs: OK

桌面定稿锚点（HTML id 集合校验）：锚失效 0
en build-info macOS 行：shasum -a 256（R3-1）| zh build-info 说明句：<平台>/<版本号>（R3-2）

$ audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
```

（桌面 md/pdf 已按 R3-1/R3-2 重出：12:53 版之上的增量。残留断言与 2026-12-18 节同口径，复跑 0 处。）

## 2026-12-21 遗留项处置轮（实施 AI：ZCode / GLM-5.4，真实输出）

```
$ uv run --no-project python -I <skill>\scripts\audit_manual.py --root C:/work/iCode --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
基准章数: 32  映射: 32
skill 拷贝: 4 份已核对（内容差异见问题列表）
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===        exit 0

$ uv run --no-project python -I <skill>\scripts\check_links.py <getting-started/build-info/faq 各 zh+en> <快速上手手册> <桌面定稿>
   桌面定稿：内锚引用: 267 | 失效: 0 | 第三方外链: 0 | 裸 URL: 43；其余 7 个文件失效 0、第三方外链 0
结论: PASS                                                        exit 0

$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 42 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs
check_docs: OK                                                    exit 0

$ uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check FAILED — 7 error(s), 0 warning(s)         exit 1
```

strict 的 7 条与上文逐条相同（`.github/workflows/cd.yml` 同事 skip_ci 批次 marker），非本批次。

zh/en 结构对等（自写脚本，按标题 / 围栏 / 列表 / 表格行 / 连续空行计数）：`getting-started.md` 与 `build-info.md` 两对 zh=en；14 条新增句子中英文各出现 1 次。`PARITY: PASS`

桌面定稿 PDF（pypdf 复核，书签脚本自校验通过后）：

```
pages 150 | PageMode /UseOutlines | bookmarks 50 | links {'in-document': 280} | non-jump targets 0
```

链接修复前同口径：`links {'in-document (/Dest)': 270, '/URI': 10}`，10 条 URI 为 `file:///…/0.38.2更新后/{approval,compaction,web-tools,memory,models,workspaces,hooks,skills}.md`；0.38.0 版 PDF 为 279 条文档内跳转、0 条外跳。

门禁盲区（责任人同意后已补）：原因——`check_links.py` 只校验 `#` 锚点与 http 外链，相对 `.md` 链接不计数不报错；`audit_manual.py` 的逐章比对做链接归一化，上述 10 处死链接由此漏过。已补两道机器门禁，红 / 绿证据（真实输出节选）：

```
audit_manual.py --pdf <链接修复前\AIxCoding-CLI用户手册.md>   # 新检查 G
=== 审计不通过：10 项问题 ===
 - 基准链接不是页内锚点（PDF 里是指向本机文件的死链接，改为 `#<标题 slug>`）：L566 ](../configuration/memory.m …   exit 1

audit_manual.py --pdf <修复后的定稿>（USERPROFILE 指向含一份被改动拷贝的临时目录）   # 新检查 H
=== 审计不通过：6 项问题 ===
 - skill 拷贝不一致（改 skill 必须所有拷贝同改）：.fake/…/SKILL.md 内容不同 …   exit 1

add_bookmarks.py final.md <链接修复前 pdf 的临时副本>   # 写入前链接注释校验
 - PDF 有 10 条链接不是文档内跳转（定稿含相对 .md 链接或外链；…）
     第 15 页 /URI file:///…/configuration/memory.md …   exit 1，未写入
```

修复后的定稿：audit exit 0（`skill 拷贝: 4 份已核对`），`add_bookmarks.py` 正常写入 50 条。

备份：`20261210\0.38.2更新后\遗留项修复前备份-20261221\`（改动前的 md / html / pdf、增量清单、SKILL.md；子目录 `链接修复前\` 为链接修复前的三件；子目录 `skill-四份拷贝-第二轮修改前\` 为加门禁前的四份 skill）。修订历史行改为完整要点后，桌面定稿按同一管线再次重出，复核结果不变：`pages 150 | PageMode /UseOutlines | bookmarks 50 | links {'in-document': 280} | non-jump targets 0`。

### 交付节

| 文件（`20261210\0.38.2更新后\`） | 大小 |
|---|---|
| `AIxCoding-CLI用户手册.md` | 529819 B |
| `AIxCoding-CLI用户手册.pdf`（150 页，50 书签） | 4365333 B |
| `AIxCoding-CLI用户手册.html` | 669477 B |
| `AIxCoding-CLI用户手册内容增量（0.38.0→0.38.2，20261130→20261221）.md`（skill §十一固定五段） | 6451 B |

另：桌面《AIxCoding-CLI快速上手手册.md》。

## 2026-12-21 收尾核对轮（评审 AI ZCode / GLM-5.4 复跑，真实输出）

```
$ git fetch origin && git rev-parse --short HEAD origin/main_aixcoding_cli_0.38.2
9026e42f / 9026e42f（未推送提交 0）

$ uv run --no-project python -I <skill>\scripts\audit_manual.py --root C:/work/iCode --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
基准章数: 32  映射: 32
skill 拷贝: 4 份已核对（内容差异见问题列表）
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===        exit 0

$ uv run --no-project python -I <skill>\scripts\check_links.py <同前 8 个文件>
结论: PASS                                                        exit 0

$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 42 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs
check_docs: OK                                                    exit 0

$ uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check FAILED — 7 error(s), 0 warning(s)         exit 1（同前，同事批次）
```

交付物比对（sha256，对照第六轮实施 AI 的最终构建产物）：`AIxCoding-CLI用户手册.md` 529819 B（15:13 由开发 AI 用修复后的管线重写，内容相同）、`.pdf` 4365333 B、`.html` 669477 B——三者逐字节相同。PDF：`pages 150 | PageMode /UseOutlines | bookmarks 50 | links {'in-document': 280} | non-jump targets 0`。四份 skill 拷贝：SKILL.md / audit_manual.py / add_bookmarks.py 哈希一致。
