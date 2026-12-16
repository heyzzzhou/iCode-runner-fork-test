# Windows 单版本安装与卸载验证记录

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

2026-12-16 完成以下验证，未提交或发布。

| 项目 | 证据与限制 |
|---|---|
| S1 卸载 | PowerShell 实测只移除摘要匹配的命令，保留不同内容及其他文件，PATH 按整项移除。系统登记、取消卸载及卸载后重装仍需在一次性 Windows 环境实测。 |
| S2 修复 | 本地 x86_64 v0.35.4 原包在隔离目录通过 PYAPP_INSTALL_DIR_CHRYS 和 --version 复现 alias / os error 2。去掉覆盖变量后在测试目录构造独立锁文件，运行 Move-BrokenRuntime 移走故障子目录，再用原包指向原测试位置重试，返回 0.35.4，python.exe 和 chrys-runtime.exe 均重建。此试验分步执行，不覆盖真实向导确认和实际进程竞争。 |
| S3 日志 | 已实测日志追加、结构化密钥及进程参数脱敏、非目标错误拒绝修复。隔离的安装脚本预检记录了快捷方式冲突。仍需实测界面与登记失败路径。 |
| 编译 | 使用 build.ps1 固定的 Inno Setup 7.1.1，校验编译器 SHA-256 和签名。ISCC 分别按 x64os 和 arm64 编译通过。x86_64 使用本机原始 ZIP。ARM64 原始 ZIP 下载失败，使用本机 v0.35.4 旧安装包中未压缩的 ARM64 PE 作编译验证，未和正式 ZIP 独立比对，不得作为正式制品发布。 |

## 回归与检查

- `uv run --no-cache --no-sync pytest -n0 -q -p no:cacheprovider aixcoding/tests/windows_setup/test_setup_repair.py aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py::test_distribution_materials_static_contract aixcoding/tests/packaging/test_release_installers.py aixcoding/tests/branding/test_command_contract.py` 使用独立临时目录，最终 88 项通过。
- `uv run --no-cache --no-sync python aixcoding/tools/verify.py --smart --paths <本批次 13 个文件>` 首轮临时路径转义错误，更正后定制套件 1849 通过、74 跳过、30 失败。上游 Smart Test 收集 43773 项，选中 0 项。手册包含内部目录名的失败已更正并定向复测通过。其余失败涉及内网安装脚本退出码、macOS 打包、发布版本、自动更新和遥测，未证明均为基线问题。未取得全绿结果。
- PowerShell 脚本语法检查、定向 Ruff check 和 format --check、git diff --check 通过。文档闭环检查仍需自审签认。
