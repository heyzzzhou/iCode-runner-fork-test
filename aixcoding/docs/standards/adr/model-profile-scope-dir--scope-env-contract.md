# ADR-model-profile-scope-dir--scope-env-contract：模型目录作用域环境变量契约与未知值回退

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py

命名与编号：文件统一放 standards/adr/<batch-slug>--<decision-slug>.md，H1 加 ADR- 前缀；
batch-slug 必须对应既有批次目录，决策 slug 在本批次内稳定且唯一。旧 NNNN-标题.md 保持兼容，
ADR-0023/0024 是最后两个旧数字编号；新 ADR 不再取全局数字高水位。
-->

- 责任人：施利利
- 状态：被取代（被 ADR-model-profile-scope-dir--write-isolated-fallback 取代）
- 确认日期：2026-12-17
- 确认意见：（可选；审阅中形成的判断、附加条件或保留）

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md §6 / §9`、`DIRECTORY.md §3` 为准。

## 背景

桌面端与 iCode 各自把模型 profile 写在 `<config_dir>/models`，同步时双方 profile 互相覆盖。
需要一个「作用域开关」让 AIxCoding 的 profile 落到独立目录，且桌面端不传绝对路径、不处理
OS 路径差异。本决策同时解决三个子问题：开关的形态（值 vs 路径）、未知值的处理姿态
（回退 vs fail-closed）、以及**影响面边界**（只动 model，不能波及 session/skill 等其它能力）。

## 决策

1. **形态**：用环境变量 `CHRYS_MODEL_PROFILES_SCOPE` 传**作用域值**，不是绝对路径：
   - 未设置 / `icoding` → `<config_dir>/models`（默认、旧行为）
   - `aixcodingDesktop` → `<config_dir>/aixcodingDesktopModels`
   - 目录名与取值是与桌面端跨仓库约定的对外契约，双方严格一致。
2. **变量名独占**：不复用 `CHRYS_MODEL_PROFILE`（该名已表示"当前选中的 profile id"）。
3. **未知值**：记录 warning 后回退 `icoding`，**不 fail-closed、不报错退出**。
4. **影响面边界（硬约束）**：作用域只覆盖 model profile 的读/写/同步三面。只改三个 model
   专属目录函数，不碰 `config_dir` 根、`PlatformInfo` 字段或任何其它能力的路径函数；
   session / agent profile / skill / `settings.yaml` / trajectory key / `.aixcoding*` 目录
   位置一律不变，并由隔离断言测试钉死。
5. **过渡期**：桌面端先升级、iCode 未升级时桌面端双写新旧目录；待所有受支持 iCode 版本升级
   后再评估取消双写（属后续独立变更）。

## 理由

- **为何作用域值而非绝对路径**：桌面端不掌握 iCode 的 `config_dir` 规则（Windows `%APPDATA%`
  vs POSIX `~/.chrys`），传值可把路径知识收敛到 iCode 单一事实源，符合 R1「非侵入优先」。
- **为何不复用 `CHRYS_MODEL_PROFILE`**：语义不同（选中 id vs 目录作用域），复用会造成静默串味。
- **为何未知值回退而非 fail-closed**：桌面端与 iCode 升级不同步是常态；fail-closed 会让
  先升级的桌面端直接不可用。按 §9「降级优先（宁缺毋错）」，回退 + warning 可查，兼顾可用性与
  可追溯；严格 fail-closed 留待全部版本升级后单独变更。
- **为何划死影响面边界**：责任人明确要求 model 改动不得影响 session/skill 等通用能力。
  改 `config_dir` 根（备选④）会波及全部能力目录，是本次否决的首要原因；symlink（②）与
  monkeypatch（③）要么目标落空、要么脆弱不可追溯，均已否决（详见 design 备选对比）。
- **为何需要单一事实源 helper**：三个消费点（读/写/同步）各拼一次路径，不收敛就会读写分家、
  state 与 profile 分离；helper 让三面共用一处映射，隔离边界也在此一处可审计。

## 后果

- 新增定制模块 `src/chrys/service/aixcoding/models/paths.py`，成为模型目录映射的唯一事实源；
  三处消费点（含两处上游 lazy 挂点）均委托它。
- 两处上游函数体改动（`registry::_default_user_dir`、`serializer::_user_profiles_dir`）走 R2
  审批并登记为定制点（孪生）；`catalog::catalog_directory` 在定制包内改，无 R2 义务。
- 双 AI 自审与验收必须包含**隔离断言**：设置作用域后其它能力目录逐字不变；任何其它能力误切
  视为 blocker。
- 双方须在协议文档锁定变量名与两个取值；桌面端承担过渡期双写与降级重试，iCode 承担未知值
  回退与 warning（按 §9 归入用户功能事件双写两卷）。
- 撤销代价：环境变量是对外契约，改动须双方同步；本批代码 revert 即净，但契约值一旦广播给
  桌面端用户配置，撤回需协调——这正是「撤销代价高」成立、需本 ADR 的原因。
