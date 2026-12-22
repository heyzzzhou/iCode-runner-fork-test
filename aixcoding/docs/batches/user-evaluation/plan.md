# 任务清单：用户评价弹窗（user-evaluation）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

交付完成阶段（2026-12-10）：代码、测试、mock、评审修复与文档收尾均已完成，并由责任人
提交/推送 PR 168（评审基线 head `cc47c0cb`）；本批次不更新用户手册（责任人裁决）。
独立评审轮 1 已收敛；design.md、ADR、self-review.md 均已由责任人签认，B1 已由责任人
确认/重签闭环，当前 design.md 正文为已批准版本。I1 按设备累计、A10 两端之和为 100
已于 2026-12-10 明确确认。上游 CI macOS 分片已重跑至绿，test-plan 手工验证步骤 4、5
已在真机复验通过。
**人工验证发现的 1–10 评分按钮不可见、四项界面调整、提交成功按钮复位、Windows 测试断言、
评审 B2 阈值锚定和 F-b/F-c 文档漂移均已修复。**

## 待办

- [x] 责任人确认 design.md 假设 I1：按设备累计（2026-12-10 明确确认，非仅签认默认）
- [x] 责任人签认 design.md 和 ADR（R10）
- [x] 实施 service 档：`service/aixcoding/evaluation/{state,rules,client}.py`
- [x] 实施 app 档：`app/aixcoding/tui/evaluation/{dialog,flow}.py`
- [x] 实施 mock：`aixcoding/mock/evaluation/`，挂载到 `:7777` 组合服务并登记
- [x] 实施上游接线：`app/tui/app.py` 两处（design.md R2 清单；每处 5 行、共 10 行）
- [x] 刷新上游生成物 `tests/architecture/trajectory_wait_manifest.json`（+10 行，责任人 2026-12-09 批准）
- [x] 编写测试（test-plan.md 覆盖矩阵，现为 98 个用例，含评审 B2 新增阈值锚定用例）
- [x] 用户手册：责任人不要求更新，已删除此前新增的页面和索引条目，`aixcoding/manual/` 无改动
- [x] 机器验证：定制测试、ruff、格式检查、类型检查、R2/R3 检查、定制点对账、文档检查
- [x] 评审 P1：责任人批准上游接线每处 5 行、共 10 行；design.md 与 ADR 的行数表述已修订
- [x] 评审 F1：责任人确认 `deptId` 与 `deptName` 都要上报；注释、测试名、文档统一为 11 个字段
- [x] 评审 F2–F5：design 补充模态等待上限及其后果；状态读取降级写详细日志；删除无调用方的
  `score_hints()`；更新过时的备忘
- [x] 评审 F2 后续：责任人裁决评价弹窗改为最高显示优先级，删除等待逻辑；A20、design、test-plan
  已同步（此前「超时后保留 3 天抑制是否可接受」的确认事项随之关闭）
- [x] 责任人重签 design.md 与 ADR，并把确认日期改为 `2026-12-08`（评审 P2 的一半）
- [x] 责任人裁决 `.trae/` 目录留在本地、不提交（评审 P3）；它不在暂存区，但本地 R2/R3 检查
  仍会对它报错
- [x] 评审 AI 复审完成，责任人签认 self-review.md（评审 P2）；`check_docs.py --closure` 通过
- [x] 责任人在本机终端运行 Smart Test：`2 failed, 16125 passed, 10 skipped`；2 个失败为带严格
  时间限制的测试，在本机和沙箱内单独运行均通过，判为负载问题，与本变更无关（详见
  verification.md）
- [x] 本地补跑架构检查：`tests/architecture` 1348 个用例通过（含刷新后的等待节点清单检查）
- [x] 脚本化端到端冒烟：真实应用、真实登录会话对接 mock，第 5 轮后弹出、填写、提交成功、
  写入 14 天抑制
- [x] 责任人重签 design.md（R2 表新增了等待节点清单一行；确认日期 `2026-12-09`）
- [x] 人工验证：步骤 1–3、6–9 已执行；界面调整后步骤 4–5 已在真机复验通过，主题无变化
- [x] 本批次已由责任人提交为 PR 168（head `cc47c0cb`）
- [x] 人工验证发现的界面缺陷：1–10 评分按钮不可见。已修复（评分按钮改为普通按钮、评分行
  高 3 行、弹窗高度 25 → 23 行），补回归测试，当时本批次 95 → 96 个用例通过；只改定制目录，
  design.md 无需重签
- [x] 回归测试曾把责任人本机的主题设置改写为 `textual-light`（应用背景因此变白）。已在测试
  文件内隔离配置目录，设置已恢复为 `chrys`，复验时用户目录无变化
- [x] 人工验证提出的界面调整：各组之间增加间距；文本框下方增加必填项提示。为保持在 24 行
  以内，评分按钮由 3 行减为 2 行（去掉顶部横线）。当时本批次 96 → 97 个用例通过
- [x] 四项界面调整完成：评分选中样式、时间分配改为两个百分比输入框、标签与控件间距、
  点击提交时才校验；当时本批次 97 个用例通过
- [x] 提交成功后按钮标签复位为「提交评价」，避免与成功提示产生「提交中」的错觉；补了时序断言
- [x] 评审 B2：阈值改为硬编码边界 4，并新增常量断言 5；变异为 4 时 2 个用例失败，修复后 98 个通过
- [x] 评审 F-a：`note_completed_turn()` 注释明确 `gated()` 不参与计数是有意设计
- [x] 评审 F-b/F-c：test-plan 测试名、文件名、A23 生成物与 plan 状态已同步
- [x] Windows 定制测试的平台绑定断言已改为接受 `IsADirectoryError` / `PermissionError`
- [x] 责任人确认 A10 时间分配口径：两端之和为 100，填一端另一端自动调整（2026-12-10）
- [x] B1 闭环：责任人确认/重签 design.md（2026-12-10），当前正文为已批准版本
- [x] 责任人在本机终端复验界面（test-plan 手工验证步骤 4、5），主题无变化
- [x] 上游 CI macOS 分片已重跑至绿（PR checks 0 failing）
- [x] 本轮评审修复与文档收尾已提交并推送 PR 168（git 写操作由责任人执行/授权）
- [x] 责任人反馈 hv_engagement 提交值写反：弹窗 `_engagement` 语义反转为「执行操作类」所占
  百分比，5 处测试断言同步，requirements.md A10 表述更正（2026-12-22）；本批次
  evaluation + mock 共 98 个用例通过，ruff、三平台类型检查、check_docs --closure 通过，
  design.md 无需重签

## 挂起与备忘

- 上游接线行数：`ruff format` 会在 `with` 块内的惰性导入之后强制保留 1 个空行，因此每处
  5 行、共 10 行（签认时为 4 行/8 行）。责任人已于 2026-12-08 批准按 10 行修订，design.md
  与 ADR 的行数表述已更新；签认头部只能由责任人本人重签，AI 不代填。
- 测试文件命名：`aixcoding/tests` 下没有 `__init__.py`，pytest 要求测试文件基名全仓唯一。
  本批次文件已改名为 `test_evaluation_*.py`，避免与 `tests/auto_update/test_*.py` 重名。
- `uv run` 在当前开发机上不可用：它在 PATH 中先找到 Python 2.7 并报错。验证时直接使用
  `.venv/bin/` 下的 `pytest`、`ruff`、`python -m ty`；该问题与批次无关，不改动仓库。
- 沙箱内 pytest 的默认系统临时目录创建失败，需传 `--basetemp`。该目录放在仓库内时：
  ① 必须在验证结束后删除，否则 R2/R3/定制点对账会把它当作上游改动；
  ② `internal_installer` 的安装脚本测试会因临时 HOME 路径含仓库名 `iCode` 而误报，
  该测试需改用仓库外的 `--basetemp` 复跑。
- 本机没有 `sha256sum`（只有 `shasum`），`tests/telemetry/test_binary_cd.py` 的 6 个用例
  因此失败，与本批次无关。
- 用户手册：本批次不更新。`aixcoding/manual/` 下不得残留评价弹窗的页面或索引条目。
- 「中断的轮次不会触发成功回调」已由 `test_evaluation_flow.py::test_interrupted_turn_is_not_counted` 锚定，不再列为待确认。
- 本批次及本轮评审修复已由责任人提交并推送 PR 168；后续 git 写操作仍需逐条授权。
- 仓库根目录下的 `.pytest_tmp/`（Smart Test 的临时目录和日志 `smart.out`）已删除，工作树中
  不再存在。它在 `.gitignore` 之外，今后在仓库内使用 `--basetemp` 后必须随手删除，否则会
  干扰 R2/R3/定制点对账。
- **Smart Test 未取得干净的通过结果**（16020 通过，73 失败 + 3 错误，全部归因于验证环境，
  详见 verification.md）。沙箱的删除保护层会拦截测试中的目录删除，沙箱内又只能把临时目录
  放在仓库内。需在关闭沙箱的终端中用默认临时目录复跑：

  ```
  .venv/bin/python aixcoding/tools/verify.py --upstream-smart --paths src/chrys/app/tui/app.py
  ```

  （本机约 40 分钟。）
