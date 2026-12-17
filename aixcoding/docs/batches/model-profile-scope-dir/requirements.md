# 需求：模型配置目录作用域隔离（model-profile-scope-dir）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

桌面端与 iCode 都把模型 profile 写在 `<config_dir>/models`，同步时互相覆盖。桌面端希望只传一个
作用域值就让 AIxCoding 的 profile 落到独立目录，且不接触 iCode 的路径规则。需要 iCode 支持
用环境变量切换模型目录，同时**保证不波及 session / skill 等其它通用能力的配置位置**。

## 目标与非目标

- 目标：
  - iCode 通过 `AIXCODING_MODEL_PROFILES_SCOPE` 识别模型配置目录，读/写/同步三面一致切到目标目录。
  - 单一事实源；未知值/helper 失效时**读可用、写隔离**，不污染共享 `models` 目录。
- 非目标：
  - **不改变任何其它能力的目录位置**：session、agent profile、skill、`settings.yaml`、trajectory
    key、`.aixcoding*` 目录一律维持现状（责任人硬约束）。
  - 不在本批改桌面端仓库代码；桌面端同步改名/双写/降级重试由桌面端批次负责。
  - 不做进程级 fail-closed（启动不因作用域值退出）、不做用户级可配置目录（固定两个作用域值）。
  - 不做历史 profile 数据迁移（旧数据留在 `models`，靠读回退继续可读）。
  - 不隔离当前选中模型指针（`CHRYS_MODEL_PROFILE` / `model.profile.active` 仍共享）。

## 用户场景

1. 桌面端启动 ACP 子进程注入 `AIXCODING_MODEL_PROFILES_SCOPE=aixcodingDesktop`：iCode 在独立目录
   读写 AIxCoding profile，与 iCode 自己的 model、与 session/skill 配置互不干扰。
2. 独立 CLI 用户不设该变量：行为与现状完全一致，旧 profile 可见。
3. 桌面端先升级、iCode 仍是旧版（或传了未知值）：旧版仍读 `models`；新版对未知值 warning 后可
   从 `models` **只读**看到旧 profile，保存/删除/catalog 同步明确失败（不落共享 `models`），
   进程不退出。

## 验收标准

- [x] AC1 设 `aixcodingDesktop` 后，读 profile、写/删 profile、catalog 同步及 `.catalog-state.json`
      全部落在 `<config_dir>/aixcodingDesktopModels`。
- [x] AC2 未设置或设为 `icoding` 时行为与现状一致（`<config_dir>/models`），旧数据可见。
- [x] AC3 未知作用域值记录 warning（同值每进程一次、双卷）后：读路径只读回退 `models`；写/删/
      catalog 同步拒绝并返回明确失败（抛 `ModelProfileScopeError` / 转 `ModelCatalogError`），
      进程不退出。已知缺口（本 PR 不新增上游文件，列 follow-up）：ACP 写/删仍归 `internal_error`；
      TUI 新建/克隆/空列表自动建档未捕获该异常。
- [x] AC4 单一事实源：三处消费点经同一 helper 得到同一路径，profile 与 state 不分家。
- [x] AC5 降级安全：默认作用域（未设置/`icoding`）下 helper import 失败或抛错时两处上游挂点回退
      原 `models`；**显式非默认作用域**下 helper 失效时不回退共享 `models`，当前操作失败。
- [x] AC6 **隔离性**：设作用域后，session / agent profile / skill / `settings.yaml` / trajectory
      key / `.aixcoding*` 目录解析结果与未设置时逐字一致，只有 model 三面改变。
- [x] AC7 行为锚定测试断言真实目录解析结果，不 mock 被依赖的上游符号（`get_platform`）。
- [x] AC8 **共享目录零修改**：故障注入（未知 scope、helper import 失败、helper 抛错）下，
      共享 `<config_dir>/models` 无新增、无覆盖、无删除文件。

## 开放问题

- 目录名 `aixcodingDesktopModels` 与取值 `aixcodingDesktop` 的最终拼写待双方协议确认（当前按
  桌面端方案锁定，见 ADR）。
- 环境变量旧名 `CHRYS_MODEL_PROFILES_SCOPE` 已按 ADR-0009 改为 `AIXCODING_MODEL_PROFILES_SCOPE`，
  桌面端需同步；未保留旧名兼容期。
- 过渡期双写何时取消，取决于所有受支持 iCode 版本升级完成的时间点（后续独立变更）。
- **follow-up（本 PR 不新增上游文件）**：TUI 新建/克隆/空列表自动建档捕获 `ModelProfileScopeError`
  并 toast（需改 `screen.py`）；ACP 写/删未知 scope 转 `AcpSessionError` → `invalid_params`
  （需改 `session_manager.py`）；显式非默认 scope + helper 失效时 TUI 启动 fail-fast 已接受。
  ACP 错误类别当前不理想，唯数据安全不受影响（写侧仍拒绝）。
