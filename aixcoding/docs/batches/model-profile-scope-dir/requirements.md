# 需求：模型配置目录作用域隔离（model-profile-scope-dir）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

桌面端与 iCode 都把模型 profile 写在 `<config_dir>/models`，同步时互相覆盖。桌面端希望只传一个
作用域值就让 AIxCoding 的 profile 落到独立目录，且不接触 iCode 的路径规则。需要 iCode 支持
用环境变量切换模型目录，同时**保证不波及 session / skill 等其它通用能力的配置位置**。

## 目标与非目标

- 目标：
  - iCode 通过 `CHRYS_MODEL_PROFILES_SCOPE` 识别模型配置目录，读/写/同步三面一致切到目标目录。
  - 单一事实源，未知值 warning 回退、不 fail-closed，兼容双方升级不同步。
- 非目标：
  - **不改变任何其它能力的目录位置**：session、agent profile、skill、`settings.yaml`、trajectory
    key、`.aixcoding*` 目录一律维持现状（责任人硬约束）。
  - 不在本批改桌面端仓库代码；桌面端双写/降级重试由桌面端批次负责。
  - 不做严格 fail-closed、不做用户级可配置目录（固定两个作用域值）。
  - 不做历史 profile 数据迁移（旧数据留在 `models`，靠回退继续可读）。

## 用户场景

1. 桌面端启动 ACP 子进程注入 `CHRYS_MODEL_PROFILES_SCOPE=aixcodingDesktop`：iCode 在独立目录
   读写 AIxCoding profile，与 iCode 自己的 model、与 session/skill 配置互不干扰。
2. 独立 CLI 用户不设该变量：行为与现状完全一致，旧 profile 可见。
3. 桌面端先升级、iCode 仍是旧版（或传了未知值）：不报错、无弹窗，profile 从 `models` 可读，
   有 warning 可查。

## 验收标准

- [ ] AC1 设 `aixcodingDesktop` 后，读 profile、写/删 profile、catalog 同步及 `.catalog-state.json`
      全部落在 `<config_dir>/aixcodingDesktopModels`。
- [ ] AC2 未设置或设为 `icoding` 时行为与现状一致（`<config_dir>/models`），旧数据可见。
- [ ] AC3 未知作用域值记录 warning 并回退 `icoding`，不报错、不退出。
- [ ] AC4 单一事实源：三处消费点经同一 helper 得到同一路径，profile 与 state 不分家。
- [ ] AC5 降级安全：helper import 失败或抛错时两处上游挂点回退原 `models`，主流程不受影响。
- [ ] AC6 **隔离性**：设作用域后，session / agent profile / skill / `settings.yaml` / trajectory
      key / `.aixcoding*` 目录解析结果与未设置时逐字一致，只有 model 三面改变。
- [ ] AC7 行为锚定测试断言真实目录解析结果，不 mock 被依赖的上游符号（`get_platform`）。

## 开放问题

- 目录名 `aixcodingDesktopModels` 与取值 `aixcodingDesktop` 的最终拼写待双方协议确认（当前按
  桌面端方案锁定，见 ADR）。
- 过渡期双写何时取消，取决于所有受支持 iCode 版本升级完成的时间点（后续独立变更）。
