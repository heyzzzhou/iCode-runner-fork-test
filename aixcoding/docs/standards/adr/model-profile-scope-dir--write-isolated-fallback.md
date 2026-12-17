# ADR-model-profile-scope-dir--write-isolated-fallback：模型目录作用域写入隔离与读降级边界

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py

命名与编号：文件统一放 standards/adr/<batch-slug>--<decision-slug>.md，H1 加 ADR- 前缀；
batch-slug 必须对应既有批次目录，决策 slug 在本批次内稳定且唯一。旧 NNNN-标题.md 保持兼容，
ADR-0023/0024 是最后两个旧数字编号；新 ADR 不再取全局数字高水位。
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-17
- 确认意见：（可选；审阅中形成的判断、附加条件或保留）

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md §6 / §9`、`DIRECTORY.md §3` 为准。

## 背景

本文取代 `ADR-model-profile-scope-dir--scope-env-contract`。旧决策定下：作用域环境变量传值不传
路径、两个取值到目录的映射、只切 model 三面目录、未知值 warning 回退 `icoding`。PR #189 评审
指出旧决策有三个必须修订的点：

1. **未知值回退共享目录不安全**：`models` 是桌面端与 iCode 共用的目录，旧规则下未知 scope 会让
   读、写、删、catalog 同步全部重新落到共享 `models`，恰好重新引入本批要解决的互相覆盖；
   `apply_catalog()` 的 `upgrade_clear` 清理逻辑在特定目录状态下还可能扩大为删除共享文件。
2. **helper 异常降级共享目录不安全**：即使明确设置 `aixcodingDesktop`，helper import/执行失败时
   两个上游挂点 `except Exception` 回退共享 `models`，读、写、同步三面还可能行为不一致。
3. **环境变量名与落层不合规**：fork 新增变量按 ADR-0009 应使用 `AIXCODING_*` 前缀；
   helper 只依赖 foundation 与标准库，按 R9 最低容纳档应落 kernel，而不是 service。

## 决策

1. **变量名改为 `AIXCODING_MODEL_PROFILES_SCOPE`**（遵守 ADR-0009，无旧名兼容期；该变量尚未
   正式发布，桌面端同步改名）。
2. **作用域映射不变**：
   - 未设置 / `icoding` → `<config_dir>/models`
   - `aixcodingDesktop` → `<config_dir>/aixcodingDesktopModels`
   - 未知值不再视为 `icoding`，按下第 3 条处理。
3. **读写分离的降级策略**：
   - **读路径**（registry 列表/加载、catalog 读 state/归属判断）：已知作用域返回对应目录；未知值
     记录 warning（每进程同值一次，双卷）后**只读回退** `<config_dir>/models`，保证旧数据可见。
   - **写路径**（保存/删除 profile、`apply_catalog`、`write_catalog_state`）：未知值记录 warning 后
     **抛 `ModelProfileScopeError`（catalog 转 `ModelCatalogError`）拒绝写入/同步**，不得在共享
     `models` 目录新增、覆盖或删除任何文件；进程不退出，用户操作返回明确失败（TUI toast；catalog
     保留旧列表并记日志）。
   - **默认作用域（未设置/`icoding`）下 helper 失效**：两处上游挂点仍回退 `<config_dir>/models`
     （同一目录，安全降级，保持可用）。
   - **显式非默认作用域下 helper 失效**（import 失败或执行抛错）：不得静默回退共享 `models`；
     上游挂点直接抛错让当前操作失败。
4. **helper 落层到 kernel**：移至 `src/chrys/kernel/aixcoding/model_paths.py`（只依赖 foundation +
   标准库，符合 R9 最低档）；service 侧（catalog）与上游两挂点均可直接 import。
5. **保留两处显式上游挂点**（`registry::_default_user_dir` 读、`serializer::_user_profiles_dir`
   写），不改为 startup 运行时 patch；R2 文件清单仍为这两个文件，挂点内容按本 ADR 调整。
6. **影响面隔离边界与过渡期双写不变**：只切 model 读/写/同步目录，session / agent / skill /
   `settings.yaml` / trajectory key / `.aixcoding*` 目录一律不动；过渡期桌面端双写仍在。

## 理由

- 读与写的最坏后果不对称：读回退只影响可见性，写回退会破坏另一端的数据；因此未知 scope 读可用、
  写必拒，而不是一刀切 fail-closed 或一律回退。
- 显式非默认 scope 表示调用方明确要求隔离，静默回退共享目录会让「以为隔离了」变成数据互相覆盖，
  因此失败必须显式；默认作用域下回退到同一目录没有安全代价，保留降级可用性。
- 环境变量名与落层按既有规范（ADR-0009 / R9）修正，不引入规范例外。
- startup 运行时 patch 方案依赖私有函数形状与启动入口，代码量与测试量更大且更隐蔽；两处显式
  上游挂点可见、可审查，评审结论为「修正降级后最推荐」。

## 后果

- `src/chrys/kernel/aixcoding/model_paths.py` 成为唯一事实源，拆分
  `read_model_profiles_dir()` / `write_model_profiles_dir()` 与 `ModelProfileScopeError`。
- 上游两挂点按作用域区分降级：默认 scope 失败回退 `models`，显式非默认 scope 失败抛错。
- `catalog.py` 增加写侧入口 `catalog_write_directory()`，`apply_catalog()` / `write_catalog_state()`
  走写侧解析；读侧 `catalog_directory()` / `catalog_state_path()` 走读侧解析。
- 测试必须包含故障注入断言：未知 scope、helper import 失败、helper 抛错时，共享 `models` 目录
  零新增、零覆盖、零删除。
- 桌面端须同步改名 `AIXCODING_MODEL_PROFILES_SCOPE`；旧变量名不保留兼容。
