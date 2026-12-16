# Windows 单版本安装与卸载验证记录

## 2026-12-16 S2 硬链接修复与真实向导复测

在 Windows x86_64 临时标准用户下验证 v0.35.4 应用和本次修复后的 Setup。x64 安装器 SHA-256 为 `312FFAAADFDD2493583F6726950B2C58E0A969B5AAE693E2EB97B64B63B2240C`。仅将测试进程的代理指向不可用端口，未断开主机网络。ARM64 完成编译，仍需原生验收。

1. 首装后跨目录执行 `aixcoding-cli --version` 返回 0.35.4。核对安装文件摘要、开始菜单快捷方式目标和卸载登记。
2. 仅重命名当前版本的 python.exe、chrys-runtime.exe。保留两个 DLL，用 fsutil 确认 pythonw.exe 与 chrys-runtimew.exe 为同一文件的两个硬链接。原脚本在这一场景两次报告 pythonw.exe 占用。
3. 真实向导中选择否，辅助脚本报告 42，取消退出后 Setup 返回 7。日志记录 repair declined，未重试，两份原文件摘要不变。
4. 保持现场再次安装并选择是。日志依次出现 os error 2、repair approved、repair backup、一次 retry exit=0、verification successful 和 installation completed。Setup 返回 0。仅一份备份，备份与重建的两个命令均与原件摘要一致。CLI 跨目录返回 0.35.4。
5. 调用注册表中登记的卸载程序静默卸载，返回 0。卸载项、命令、快捷方式、清单和新增 PATH 项均移除，备份保留。随后清理测试账号和配置文件。

新增 `test_repair_releases_runtime_probes_before_moving` 在修复前复现 pythonw.exe 占用，修复后验证硬链接与独立副本均可备份，真实占用的 python314.dll 仍会阻止移动。Windows Setup 定向套件 6 项通过。定制回归 1735 通过、58 跳过、23 失败，与 e82a7df3 的已复现失败节点集合一致。上游 Smart Test 选中 0 项。

## 设计阶段基线核对

2026-12-15 在 D:\python\iCode 读取提交 825bf613221e，排除未提交实验对判断的影响。

| 已执行命令 | 结果 |
|---|---|
| `git -c safe.directory=D:/python/iCode show HEAD:aixcoding/release/windows-setup/setup.iss` | 原版使用 Uninstallable=no。启动失败或非零返回一律提示关闭会话，未展示底层错误。 |
| `git -c safe.directory=D:/python/iCode show HEAD:aixcoding/release/windows-setup/verify-install.ps1` | 原版检查 `chrys\bin` 下的命令、摘要、版本和 PATH，创建当前用户快捷方式。 |
| `git -c safe.directory=D:/python/iCode show HEAD:src/chrys/app/installer.py` | 原命令检查活动进程，并有自己的旧运行时清理逻辑。 |
| `git -c safe.directory=D:/python/iCode show HEAD:src/chrys/app/uninstaller.py` | 原卸载实现包含整个命令目录及 PyApp 相关路径，不适合直接作为限定清理范围的系统卸载入口。 |

现场反馈表明移除对应数字目录后重启 CLI 可恢复。缺失解释器的初始原因尚未查明。

## 文档检查

`uv run --no-cache --no-sync python aixcoding/tools/check_docs.py` 返回 OK。此项允许草案，不代表已签认或通过合并检查。

## 功能验收

2026-12-16 的首轮本地验证如下。后续复核见下文。

| 项目 | 证据与限制 |
|---|---|
| S1 卸载 | PowerShell 实测只移除摘要匹配的命令，保留不同内容及其他文件，PATH 按整项移除。系统登记、取消卸载及卸载后重装仍需在一次性 Windows 环境实测。 |
| S2 修复 | 本地 x86_64 v0.35.4 原包在隔离目录通过 PYAPP_INSTALL_DIR_CHRYS 和 --version 复现 alias / os error 2。去掉覆盖变量后在测试目录构造独立锁文件，运行 Move-BrokenRuntime 移走故障子目录，再用原包指向原测试位置重试，返回 0.35.4，python.exe 和 chrys-runtime.exe 均重建。此试验分步执行，不覆盖真实向导确认和实际进程竞争。 |
| S3 日志 | 已实测日志追加、结构化密钥及进程参数脱敏、非目标错误拒绝修复。隔离的安装脚本预检记录了快捷方式冲突。仍需实测界面与登记失败路径。 |
| 编译 | 使用 build.ps1 固定的 Inno Setup 7.1.1，校验编译器 SHA-256 和签名。ISCC 分别按 x64os 和 arm64 编译通过。x86_64 使用本机原始 ZIP。ARM64 原始 ZIP 下载失败，使用本机 v0.35.4 旧安装包中未压缩的 ARM64 PE 作编译验证，未和正式 ZIP 独立比对，不得作为正式制品发布。 |

## 2026-12-16 PR #187 增量复核

### 定向测试与编译

在 Windows 上执行以下命令，使用独立的 pytest 临时目录。原批次 88 项通过。本次增加 2 个旧安装用例并复查 1 个临时失败的 mock 用例，共 91 项通过。

```powershell
uv run --no-cache --no-sync pytest -p no:cacheprovider -n0 -q --tb=short `
  --basetemp "$(Join-Path $env:TEMP ('pr187-'+[guid]::NewGuid()))" `
  aixcoding/tests/windows_setup/test_setup_repair.py `
  aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py::test_distribution_materials_static_contract `
  aixcoding/tests/packaging/test_release_installers.py `
  aixcoding/tests/branding/test_command_contract.py `
  aixcoding/tests/mock/test_update_server.py::test_post_reset_restores_defaults_and_empties_log
```

- 原预检在无清单且摘要不同的双命令现场抛出 `Unmanaged command`。修订后分别测首装、同包、已管理升级、无清单副本与硬链接、缺件、混合摘要、伪造文本和外部链接。
- `test_legacy_confirmation_flow` 在临时目录运行验证脚本，将开始菜单和 PATH 查询指向测试目录，用临时编译的命令模拟 CLI。未确认返回 43，确认前替换两个命令后返回 1，均未调用安装。恢复原件、确认覆盖后返回 42，原目录仍在。再确认修复后返回 0，核对两次调用、命令摘要、保留预存 PATH 归属和临时快捷方式。向导静默分支只做源码断言。
- 分别在脚本副本移除卸载前摘要筛选、删除前摘要复查、占用探测、重解析点检查，或放宽错误解析与移动时的数字限制。6 次对应探针均非零退出，工作区脚本未替换。
- 取上文两个 v0.35.4 样本，在隔离目录为每个样本创建双命令硬链接，以不同目标摘要调用 `Get-LegacyInstallHash`。两次均返回与原样本 SHA-256 一致的摘要。重新用 ISCC 编译 x86_64 和 aarch64 Setup 均成功。ARM64 样本来自旧安装包，未核对正式 ZIP。
- 真实 Windows 向导、注册表卸载项、离线损坏恢复和卸载仍须按[测试方案](test-plan.md)在两种架构的一次性环境验收。编译和替身测试无法覆盖这些场景。

### 当前 PR 基线

`uv run --no-cache --no-sync python aixcoding/tools/verify.py --smart --paths <相对 e82a7df3 的 13 个文件>` 总退出码 1。定制测试 1734 通过、58 跳过、23 失败。上游 Smart Test 收集 43772 项，选中 0 项，退出码 0。未执行上游全量。

从 `git archive e82a7df3` 解出的 PR 父提交运行初次回归的 24 个失败节点，23 失败、1 通过。与最终回归逐一对比，失败节点集合完全一致，22 个 macOS 打包用例在创建符号链接时出现 WinError 1314，1 个 POSIX 包装脚本用例出现 WinError 2。另 1 个 `test_post_reset_restores_defaults_and_empties_log` 首次出现 WinError 10053，基线、定向复跑及最终回归均通过，原因未确定。

### 原批次 30 项逐项归因

原批次基于 `825bf613221e`，当时定制套件 1849 通过、74 跳过、30 失败。与当前 PR 父提交的测试集合不同。对两份基线均在独立归档目录运行，复用本地虚拟环境，将 PYTHONPATH 指向该归档的 src 和根目录。按失败日志中的完整 pytest 节点名执行 `uv run --no-cache --no-sync python -m pytest -n0 -p no:cacheprovider --tb=short -q <节点列表>`，使用独立临时目录。

原基线复现 29 项。仅手册静态契约在基线通过，原稿的日志与备份路径含内部名称，已在首次提交前更正，当前定向复测通过。下表路径相对 `aixcoding/tests/`。基线复现仅说明该提交在本环境已出现相同失败，不代表其他平台也会失败。

| 序号 | 测试节点 | 对照结果 |
|---|---|---|
| 1 | `auto_update/test_runner.py::test_posix_wrapper_scripts_are_valid_shell` | 基线复现，找不到 shell (2) |
| 2 | `internal_installer/test_install_internal_mirror_scripts.py::test_distribution_materials_static_contract` | 本批次手册暴露内部目录名，已修复 |
| 3 | `internal_installer/test_install_internal_mirror_scripts.py::test_install_ps1_rejects_invalid_version_before_download[-powershell]` | 基线复现，无效版本返回 0 |
| 4 | `internal_installer/test_install_internal_mirror_scripts.py::test_install_ps1_rejects_invalid_version_before_download[-pwsh]` | 基线复现，无效版本返回 0 |
| 5 | `internal_installer/test_install_internal_mirror_scripts.py::test_install_ps1_rejects_invalid_version_before_download[not-a-version-powershell]` | 基线复现，无效版本返回 0 |
| 6 | `internal_installer/test_install_internal_mirror_scripts.py::test_install_ps1_rejects_invalid_version_before_download[not-a-version-pwsh]` | 基线复现，无效版本返回 0 |
| 7 | `packaging/test_macos_pkg.py::test_build_uses_unsigned_native_tools_and_records_outputs[aarch64]` | 基线复现，符号链接权限不足 (1314) |
| 8 | `packaging/test_macos_pkg.py::test_build_uses_unsigned_native_tools_and_records_outputs[x86_64]` | 基线复现，符号链接权限不足 (1314) |
| 9 | `packaging/test_macos_pkg.py::test_native_failure_cannot_publish_a_partial_output` | 基线复现，符号链接权限不足 (1314) |
| 10 | `packaging/test_macos_pkg.py::test_native_xml_serialization_is_accepted_but_changed_architecture_is_not` | 基线复现，符号链接权限不足 (1314) |
| 11 | `packaging/test_macos_pkg.py::test_runner_install_probe_covers_first_install_upgrade_reinstall_and_user_bootstrap[0.35.4-dev-other]` | 基线复现，符号链接权限不足 (1314) |
| 12 | `packaging/test_macos_pkg.py::test_runner_install_probe_covers_first_install_upgrade_reinstall_and_user_bootstrap[0.35.4]` | 基线复现，符号链接权限不足 (1314) |
| 13 | `packaging/test_macos_pkg.py::test_runner_install_probe_covers_first_install_upgrade_reinstall_and_user_bootstrap[0.35.4rc1]` | 基线复现，符号链接权限不足 (1314) |
| 14 | `packaging/test_macos_pkg.py::test_runner_install_probe_covers_first_install_upgrade_reinstall_and_user_bootstrap[AIxCoding 0.35.4]` | 基线复现，符号链接权限不足 (1314) |
| 15 | `packaging/test_macos_pkg.py::test_staged_payload_preserves_binary_and_launches_terminal[0.35.4-aarch64]` | 基线复现，符号链接权限不足 (1314) |
| 16 | `packaging/test_macos_pkg.py::test_staged_payload_preserves_binary_and_launches_terminal[0.35.4-dev-abc1234-aarch64]` | 基线复现，符号链接权限不足 (1314) |
| 17 | `packaging/test_macos_pkg.py::test_staged_payload_preserves_binary_and_launches_terminal[0.35.4-dev-abc1234-x86_64]` | 基线复现，符号链接权限不足 (1314) |
| 18 | `packaging/test_macos_pkg.py::test_staged_payload_preserves_binary_and_launches_terminal[0.35.4-x86_64]` | 基线复现，符号链接权限不足 (1314) |
| 19 | `telemetry/test_model_wire.py::test_stream_stall_fallback_starts_a_new_model_request` | 基线复现，等待终止事件超时 |
| 20 | `telemetry/test_tool_reports.py::test_concurrent_child_reports_with_one_provider_id_follow_their_own_requests` | 基线复现，收到 Error，期望 InvocationMessage |
| 21 | `telemetry/test_tool_reports.py::test_engine_edit_reports_match_the_old_snapshot_and_correlation_contract` | 基线复现，收到 Error，期望 InvocationMessage |
| 22 | `telemetry/test_tool_reports.py::test_hosted_report_delayed_behind_a_local_call_keeps_the_observing_request` | 基线复现，收到 Error，期望 InvocationMessage |
| 23 | `telemetry/test_tool_reports.py::test_other_model_protocols_send_the_legacy_telemetry_body[anthropic]` | 基线复现，收到 Error，期望 InvocationMessage |
| 24 | `telemetry/test_tool_reports.py::test_other_model_protocols_send_the_legacy_telemetry_body[openai]` | 基线复现，收到 Error，期望 InvocationMessage |
| 25 | `tools/test_cd_release_versions.py::test_binary_versions_match_collected_release_assets[create-release-0.36.0-main_aixcoding_cli_0.36.0-v0.36.0-0.36.0]` | 基线复现，子进程输出拼接 TypeError |
| 26 | `tools/test_cd_release_versions.py::test_binary_versions_match_collected_release_assets[test-0.35.2---0.35.2-dev-e69d83a]` | 基线复现，子进程输出拼接 TypeError |
| 27 | `tools/test_cd_release_versions.py::test_binary_versions_match_collected_release_assets[test-0.35.2-main_aixcoding_cli_0.35.2--0.35.2-dev-e69d83a]` | 基线复现，子进程输出拼接 TypeError |
| 28 | `tools/test_cd_release_versions.py::test_binary_versions_match_collected_release_assets[update-release-0.35.2-main_aixcoding_cli_0.35.2-v0.35.2-0.35.2]` | 基线复现，子进程输出拼接 TypeError |
| 29 | `tools/test_cd_release_versions.py::test_binary_versions_match_collected_release_assets[update-release-1.2.3-main_aixcoding_cli_1.2.3_final-v1.2.3-1.2.3]` | 基线复现，子进程输出拼接 TypeError |
| 30 | `tools/test_cd_release_versions.py::test_binary_versions_match_collected_release_assets[upstream-tag-0.35.2-v0.35.2-v0.35.2-0.35.2]` | 基线复现，子进程输出拼接 TypeError |
