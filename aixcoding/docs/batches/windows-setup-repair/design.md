# Windows 单版本 Setup 安装修复与系统卸载设计

- 责任人：张治洲
- 状态：已确认
- 确认日期：2026-12-16
- 确认意见：已确认

## 方案概述

以提交 `825bf613221e` 的 Windows Setup 为基线。复用原有离线 EXE、`%LOCALAPPDATA%\chrys\bin`、用户 PATH 和开始菜单。仅实现以下三项，排除多版本兼容、迁移、升级回退、并存和启动器改造。

### S1 Windows 系统卸载

启用 Inno Setup 当前用户卸载，固定 `AppId=AIxCoding.CLI.User`，显示名 `AIxCoding CLI`。卸载程序、清理脚本和清单放在 `%LOCALAPPDATA%\chrys\setup`。沿用原安装验证，成功后登记命令摘要、快捷方式目标和本次新增的 PATH 项。同包重装保留首次登记的归属，避免重复条目。

卸载独立于 Python。用户确认后仅清理固定位置且归属匹配的 chrys.exe、aixcoding-cli.exe、快捷方式及独占的 PATH 项。清单不能指定任意删除路径。保留外部命令、共享文件、预存 PATH、用户数据及 PyApp 树，禁止递归删除 bin。取消时不操作，遇到占用或清单损坏时提示原因并保留重试入口。

### S2 已知 PyApp 目录故障

Setup 调用原 EXE 的 `install`。正常成功时沿用原验证，不扫描清空缓存。仅在输出同时包含 `Unable to create Chrys runtime alias`、`os error 2` 及同一 python 目录下的源 python.exe 和目标 chrys-runtime.exe 时进入故障核验。

基于当前账号的 `%LOCALAPPDATA%\pyapp\data\chrys\<完整数字>\<本包产品版本>\python` 重建并核对规范路径，禁止根据数字前缀猜测目录。确认源解释器缺失且故障目录存在、无占用和并发解包后，在向导中提示用户确认。将故障版本子目录同卷移至扫描范围外的 `%LOCALAPPDATA%\chrys\repair-backups\<唯一编号>`，使用内嵌 EXE 离线重试一次并验证命令能启动。备份仅用于保全故障现场。

用户取消、静默运行、访问被拒、自定义路径、重解析点、路径归属或并发状态不确定时不移动目录。二次失败时停止并报告日志和备份位置。禁止删除整个数字目录、结束活动进程或假报成功。

### S3 安装错误日志

Setup 在执行安装前创建当前用户日志 `%LOCALAPPDATA%\chrys\logs\setup-<时间戳>-<唯一编号>.log`。默认启用，不要求用户传入 /LOG。安装器记录启动、解包、脚本启动及卸载登记错误。PowerShell 包装原安装命令，关闭交互输入，分别读取标准输出和标准错误，记录安装、修复和验证阶段的失败内容。按阶段追加时间、版本、架构、退出码（如有）和处理结果。保留首次错误及重试结果，过滤令牌、密钥和无关进程命令行。

失败界面显示关键错误和实际日志位置。没有输出时记录可用的阶段和返回码，避免推断进程占用。写日志失败时保留原始错误并明确告知日志未写入。安装器启动前的系统拦截无法由安装器记录。

## 文件与改动清单

| 文件 | 责任 |
|---|---|
| aixcoding/release/windows-setup/setup.iss | 系统卸载登记、日志入口、错误展示及修复确认 |
| aixcoding/release/windows-setup/verify-install.ps1 | 采集安装输出、验证命令和记录归属 |
| aixcoding/release/windows-setup/maintenance.ps1 | 受限目录隔离、重试和卸载清理 |
| aixcoding/tests/windows_setup/smoke.ps1 | 离线 Setup、日志及卸载验收 |
| aixcoding/tests/windows_setup/test_setup_repair.py | 故障匹配、路径保护、清理归属及日志测试 |
| aixcoding/release/INSTALL.md | 故障修复、日志位置、系统卸载说明 |

R1 评估通过。全部位于定制目录，无上游修改或新依赖。主 CD、原 ZIP、PyApp 源码、CLI 和其他操作系统不变。

## 备选方案对比

| 方案 | 判断 |
|---|---|
| Setup 局部修复、记录错误并独立卸载 | 采用。仅改变 Windows 安装器行为。 |
| 直接调用 CLI uninstall | 依赖运行时可用，清理范围包含共用目录。 |
| 每次安装前清空 PyApp | 可能影响其他应用及活动会话。 |
| 仅提示错误并要求手工删目录 | 无法在安装向导内完成修复。 |

## 对上游隐式行为的假设

原安装命令仍负责文件复制、PATH 写入、进程检查及其内置的运行时清理。依赖实际 EXE 的错误文本和默认布局，结构不匹配时只报告错误。必须在隔离机验证移动单个故障子目录能触发原包离线重建。

## 定制点登记预告

无新增上游接点。变更仅涉及 Windows 定制分发物料、测试和说明文档。

## 验证方式

按[测试方案](test-plan.md)验证 S1 至 S3。两个架构分别核对系统卸载、内网故障重现与修复、日志落盘及脱敏。

## 风险与回退

原安装命令可能在失败前写入部分文件。失败时记录完成阶段，不承诺跨版本恢复。无法验证安全修复时停止分发该安装器，保留故障现场，不扩大清理范围。

## ADR 判定

系统卸载标识需要稳定，运行时修复依赖错误文本。见 [ADR-windows-setup-repair--single-version](../../standards/adr/windows-setup-repair--single-version.md)。
