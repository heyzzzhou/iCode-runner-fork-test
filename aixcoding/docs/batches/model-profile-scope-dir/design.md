# 设计：模型配置目录作用域隔离（model-profile-scope-dir）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-17
- 确认意见：已确认更新

## 方案概述

把「iCode 读写模型 profile 的目录」从双方各自写死的 `<config_dir>/models`，改为由环境变量
`AIXCODING_MODEL_PROFILES_SCOPE` 决定的作用域开关。桌面端只传作用域值，不传绝对路径、不处理
Windows/POSIX 差异；路径规则由 iCode 侧统一拥有。

```
桌面端 ACP 子进程 env: AIXCODING_MODEL_PROFILES_SCOPE=aixcodingDesktop
        │
        ▼
定制包 src/chrys/kernel/aixcoding/model_scope.py（scope 契约 + 默认回退判定）
    SCOPE_ENV / 作用域→目录名映射；default_fallback_dir() -> Path | None
        未设置 / icoding → <config_dir>/models；显式非默认/未知 → None（必须抛错）
        │
        ▼
定制包 src/chrys/kernel/aixcoding/model_paths.py（目录解析）
    read_model_profiles_dir() -> Path   （读侧）
        未设置 / icoding      → <config_dir>/models
        aixcodingDesktop      → <config_dir>/aixcodingDesktopModels
        未知值                → warning + 只读回退 <config_dir>/models
    write_model_profiles_dir() -> Path  （写/删/同步侧）
        未设置 / icoding      → <config_dir>/models
        aixcodingDesktop      → <config_dir>/aixcodingDesktopModels
        未知值                → warning + 抛 ModelProfileScopeError（不落共享目录）
        │
        ├── registry.py::_default_user_dir()      【上游挂点1，读 → read_】
        ├── serializer.py::_user_profiles_dir()   【上游挂点2，写/删 → write_】
        └── catalog.py::catalog_directory()/catalog_write_directory() 【定制文件，读/同步】
```

三个消费点全部委托给同一个 helper，读/写/同步三面同目录，`.catalog-state.json` 随 profile
一起进 `aixcodingDesktopModels`。上游只留两个「函数内 lazy import」挂点：正常走 `model_paths`
的读写解析，失败时在 `except` 调 `model_scope.default_fallback_dir()`；作用域常量、映射与默认
作用域判定全部在定制包，上游不含环境变量名或业务判断。未知 scope 读可用、写必拒，显式非默认
scope 下 helper 失效不回退共享 `models`（见 ADR `model-profile-scope-dir--write-isolated-fallback`）。
`_catalog_dir()` 是写侧唯一转换点：未知 scope `ModelProfileScopeError` 与 helper 不可用/失效的显式
非默认 scope 均转 `ModelCatalogError`；`apply_catalog()` 不提前 import helper，且把已解析写侧目录
传给 `write_catalog_state()`。

- **零上游改动做不到**：`config_dir` 无环境变量覆盖入口（`foundation/platform/__init__.py`
  的 `conventional_config_dir()` 写死 `~/.chrys` / `%APPDATA%/chrys`），三处路径各自硬拼，
  无现成启动钩子可在 helper 返回前注入。详见备选对比。
- **上游接触面**：2 个文件（两个私有函数体挂点），约 +24/−6 行（含调用默认回退判定的 `except`）。

### 影响面硬约束（责任人 2026-12-17 指示）

**作用域只覆盖 model profile 的读/写/同步三面，不得改变任何其它能力的目录位置。**
具体：session 目录、`agent profile` 目录、`skills` 目录、`settings.yaml`、trajectory key、
`.aixcoding*` 系列目录等一律保持现状位置；本批不得改动它们的任何路径拼装或目录根。

机制保证（为什么这条约束天然成立、且被测试钉死）：

- 改动根是**三个 model 专属函数**（`registry::_default_user_dir`、`serializer::_user_profiles_dir`、
  `catalog::catalog_directory`），它们各自拼 `config_dir / "models"`，被 model 读写链独占；
  不触碰 `get_platform().config_dir` 本身，也不触碰 `PlatformInfo` 任何字段。
- 因此同根下的其它能力目录不受影响：`config/settings.py` 的 session 根、`profiles/agents/*`
  的 agent 目录、`service/aixcoding/skill_paths.py` 的 skill 根、`config/user_settings.py` 的
  `settings.yaml`、trajectory key 均仍从原 `config_dir` 解析，路径逐字不变。
- 这正是备选方案 ④（改 `config_dir` 根）被否决的核心原因——那会波及所有能力，违反本约束。
- 行为锚测试增加**隔离断言**：设置 `aixcodingDesktop` 后，逐一断言上述各能力目录解析结果
  与未设置时完全一致（见 test-plan 覆盖矩阵）。任何其它能力误切都会令该测试红。

## 目标与验收条件

1. 设置 `AIXCODING_MODEL_PROFILES_SCOPE=aixcodingDesktop` 后，iCode 读 profile、写/删 profile、
   catalog 同步及 `.catalog-state.json` 全部落在 `<config_dir>/aixcodingDesktopModels`。
2. 未设置或设为 `icoding` 时行为与现状完全一致（`<config_dir>/models`），旧数据可见。
3. 未知作用域值记录 warning（每进程同值一次、双卷）后：**读侧**回退 `models`（旧数据可见）；
   **写/删/同步侧**拒绝落共享目录并返回明确失败，进程不退出。
4. 单一事实源：三处消费点经 helper 得到同一路径，不存在 profile 与 state 分家。
5. 降级安全：默认作用域（未设置/`icoding`）下 helper import 失败或抛错时，两处上游挂点回退原
   `config_dir / "models"`；**显式非默认作用域**下 helper 失效时不得回退共享目录，当前操作失败。
6. **隔离性**：设置作用域后，session / agent profile / skill / `settings.yaml` / trajectory key /
   `.aixcoding*` 目录的解析结果与未设置时逐字一致——只有 model 三面改变。
7. 行为锚定测试不 mock 上游被依赖符号本身（`get_platform`），断言真实目录解析结果。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| ① 定制包 helper + 2 上游函数体挂点 | 单一事实源；读/写/同步同目录；上游 diff 极小；降级天然 | 需 2 处上游接线，走 R2 审批 | 2 文件 × ~10 行 × 私有函数体挂点（低耦合） | **选用** |
| ② 桌面端 symlink/junction 把 `models` 指向新目录 | iCode 零改动 | iCode 逻辑上仍读 `models`，隔离与 state 分离都没实现，等于放弃目标；桌面端要处理 OS 差异，违背方案前提 | 0（但目标落空） | 否决：不满足需求 |
| ③ 运行时 monkeypatch 两个私有 helper | 表面零 diff | 静默 patch（R1 明确不推荐）；读取发生在 startup，patch 时机脆弱，升级语义冲突难发现 | 0 源码 diff，但高语义耦合 | 否决：脆弱、不可追溯 |
| ④ 改 `config_dir` 本身（env 覆盖根配置目录） | 一处改动覆盖全部 | 牵动 settings/session/agent/trajectory 全盘；签名与缓存机制要改；副作用远大于目标 | ≥2 文件 × 核心 platform × 高耦合 | 否决：改动面爆炸 |
| ⑤ 让桌面端双写但 iCode 永远读 `models` | iCode 零改动 | 放弃隔离目标；catalog state 仍污染 `models`；与双方约定冲突 | 0 | 否决：不满足需求 |

**R1 非侵入结论**：必须改上游，收敛为两个模型目录函数体的 lazy+import 降级挂点；业务逻辑
（作用域映射、默认回退判定）全部外置定制包。两个挂点分散是因为 `registry.py`（读）与
`serializer.py`（写/删）是两条独立调用链、无共同可拦截点；按 R1「上游扩展点分散时跟随其结构
分散接线」处理，不强行造第三处。未知 scope 的 ACP 错误类别映射与 TUI 新建/克隆/自动建档的写失败
提示列为 follow-up（责任人决定本 PR 不新增上游文件，详见 requirements 开放问题）。

## 上游改动清单（R2）

| # | 文件 | 改什么 | 预估行数 | 标记注释位置 |
|---|---|---|---|---|
| 1 | `src/chrys/service/profiles/models/registry.py` | `_default_user_dir()`（`:22-34`）改为 lazy import kernel helper `read_model_profiles_dir` 并调用；失败时在 `except` 调 kernel helper `model_scope.default_fallback_dir()`：默认作用域（未设置/`icoding`）返回 `config_dir / "models"` 回退，显式非默认/未知作用域返回 `None` 后重新抛出原异常 | +12/−3 | 函数体上方一行 `# AIxCoding model scope: delegate dir to custom helper (src/chrys/kernel/aixcoding/model_paths)` |
| 2 | `src/chrys/service/profiles/models/serializer.py` | `_user_profiles_dir()`（`:44-57`）同构改为 lazy import kernel helper `write_model_profiles_dir`；失败时同样调 `model_scope.default_fallback_dir()`，仅默认作用域回退，显式非默认作用域重新抛错 | +12/−3 | 函数体上方一行同上标记 |

**R1 细则二（逐行归属，必答）**：

- 两条挂点行均为接线行，无法外置：上游私有函数被同模块多处直接调用（`:57`/`:103`、`:65`/`:80`），
  定制包不能自己注册进这些调用点；作用域契约、映射与降级判定已全部外置到 `model_scope.py` /
  `model_paths.py`，上游仅剩 lazy import 与调用。
- 落点选择理由：helper 只依赖 `get_platform()`（foundation）+ 标准库，按 R9 最低容纳档落
  `kernel/aixcoding/model_scope.py` 与 `kernel/aixcoding/model_paths.py`；service 侧（catalog）与
  上游挂点均可直接 import（上游走 lazy）。拆分理由：`model_scope.py` 仅依赖标准库，使
  `model_paths` import 失败时上游仍可导入并判定“默认作用域可安全回退、显式非默认 scope 抛错”。
- 降级入口留上游（`except` 调用 `model_scope.default_fallback_dir()`），但“仅默认作用域可回退、
  显式非默认/未知 scope 返回 `None` 并重新抛错”的判定在定制包；上游不出现环境变量名。

## 定制包新增（R4/R9）

| 文件 | 内容 | 档位判定 |
|---|---|---|
| `src/chrys/kernel/aixcoding/model_scope.py`（新） | `SCOPE_ENV = "AIXCODING_MODEL_PROFILES_SCOPE"`、作用域映射常量、`default_fallback_dir() -> Path | None`（仅默认作用域未设置/`icoding` 返回 `config_dir/models`，显式非默认/未知 scope 返回 `None`）；仅标准库 + lazy `get_platform` | 依赖：标准库 + `get_platform`（foundation），kernel 档（R9） |
| `src/chrys/kernel/aixcoding/model_paths.py`（新） | 复用 `model_scope` 常量；`read_model_profiles_dir()`：未知值 warning + 回退 `models`；`write_model_profiles_dir()`：未知值 warning + 抛 `ModelProfileScopeError`；映射未设置/`icoding`→`models`，`aixcodingDesktop`→`aixcodingDesktopModels`，目录根为 `get_platform().config_dir`；非法值 warning 按 §9 双卷 | 依赖：`get_platform`（foundation）+ `os` + `logging` + 同包 `model_scope`，符合 R9 最低容纳档 kernel |
| `src/chrys/service/aixcoding/models/catalog.py`（改） | `_catalog_dir()` 读侧/写侧分别调 `read/write_model_profiles_dir()`；失败时调 `model_scope.default_fallback_dir()`；`write_catalog_state()` 与 `apply_catalog()` 用写侧（未知 scope 转 `ModelCatalogError` 拒绝），`apply_catalog` 的 `previous_state` 也按写侧已解析目录读取 | 定制文件，零 R2/R3 义务 |
| `src/chrys/service/aixcoding/models/__init__.py`（视情） | docstring 补记 model_paths（定制文件，随改） | — |

定制测试（`aixcoding/tests/models/test_model_profile_scope_paths.py`，新）：
覆盖三档取值（未设置 / `icoding` / `aixcodingDesktop`）的读写目录解析、未知值 warning 与读回退/
写拒绝、`catalog_directory()` / `catalog_write_directory()` 与 helper 同目录、上游两挂点在 helper
可用时返回新目录、默认作用域 helper import 失败/抛错时回退 `models`、显式非默认作用域失败不回退，
并断言故障注入时共享 `models` 目录零新增/覆盖/删除。隔离形态：monkeypatch（锚点之外的
协作对象可 mock；**不得 mock `get_platform` 本身作为行为锚**，目录解析断言须走真实 platform 单例
的 `dataclasses.replace` 重定向，与 conftest 同形态）。

无第三方依赖（R11 不适用）：标准库 `os`/`logging` + 上游已有的 `get_platform()` 即可，
无需申请、头部无审批栏。

## 对上游隐式行为的假设

| 上游行为 | 我方依赖方式 | 假设失效时的表现 |
|---|---|---|
| `_default_user_dir()` / `_user_profiles_dir()` 是本模块内路径的唯一拼装点，调用方都在同文件内（`:57`/`:103`、`:65`/`:80`） | 改函数体一处即可覆盖读/写两侧全部调用 | 上游新增别的拼装点或改用别的 entry → 新路径漏切，`--strict` 不报（无 marker 漂移），须靠行为测试发现 |
| `get_platform()` 返回 `config_dir`（`functools.cache` 单例） | helper 以它为根拼目录；测试用 `dataclasses.replace` 重定向 | 上游改名/去掉该字段 → import 或属性错误；默认作用域回退 `models`，显式非默认作用域当前操作失败 |
| 上游无 `AIXCODING_MODEL_PROFILES_SCOPE` 同名占用（已确认：只有 `CHRYS_MODEL_PROFILE` 表当前选中 id） | 用新变量名承载作用域（AIXCODING_* 符合 ADR-0009） | 上游或桌面端占用同名且语义不同 → 误解析，须双方约定锁名 |
| 桌面端传值严格为 `icoding` / `aixcodingDesktop` | 未知值读回退、写拒绝（warning 可查） | 桌面端写入别名（如 `aicode`）→ 读旧数据回退 `models`，写/同步明确失败不污染共享目录；R8 双方在协议文档锁值 |
| catalog 同步与 profile 读写共用同一目录（现状 `models`） | helper 统一返回该目录，state 随之迁移 | 上游把 state 另放他处 → 本批假设失效，state 分离，行为锚测试应覆盖同目录断言 |
| 三个 model 专属函数各自硬拼 `config_dir / "models"`，且只被 model 读写链调用；session/agent/skill/settings/trajectory 走**各自独立**的路径函数与 `config_dir` | 只改这三个函数，不碰 `config_dir` 根与 `PlatformInfo` 字段，即可隔离影响面 | 若上游把 model 与其它能力合并到同一路径函数 → 隔离断言红；若 helper 误改 `config_dir` 根 → 全部能力目录漂移，**违反硬约束**，禁止 |

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| model-profile-scope-dir:registry-dir | src/chrys/service/profiles/models/registry.py | AIxCoding model scope: delegate dir to custom helper | 1 | `_default_user_dir()` 的函数体（被 `:57`/`:103` 调用） | 低：上游重写该函数时挂点漂移，`--strict` 报计数不符；diff ≤15 行 | 〔上游等价〕上游原生提供按环境变量切模型目录的入口；〔政策变更〕双方取消隔离、回退单目录 |
| model-profile-scope-dir:serializer-dir | src/chrys/service/profiles/models/serializer.py | AIxCoding model scope: delegate dir to custom helper | 1 | `_user_profiles_dir()` 的函数体（被 `:65`/`:80` 调用） | 低：同上，与 registry 点同生共死 | 随 `registry-dir`（孪生语义点，同批退役） |


## 风险与最坏情况

- **最坏情况**：只切了读没切写（或反之），profile 与 state 分家、用户「保存成功但下次启动没了」。
  三处消费点统一委托 helper + 行为锚测试覆盖读写两侧同目录，即为防线。
- **过渡期**：桌面端先升级、iCode 未升级时不识别 `aixcodingDesktop`：按方案文档，桌面端双写
  `aixcodingDesktopModels` 与 `models`，旧 iCode 仍读 `models`；新 iCode 未知值 warning 后读回退
  `models`、写与同步拒绝落共享目录。升级收敛后由桌面端另行评估取消双写（不属本批范围）。
- **回滚**：revert 本批 PR 即净——上游两处函数体还原、helper 删除、登记表两行移除；用户侧
  `~/.chrys/aixcodingDesktopModels/` 残留无害，下批可清理。

## ADR 判定

按 `DEVELOPMENT.md §6` checklist 逐项过：

1. 有被认真考虑但否决的备选方案 → **是（决策级）**：方案 ②–⑤（symlink / monkeypatch /
   改 config_dir / 桌面端双写不隔离）在备选对比逐条留档，其中「是否容忍非零上游改动」
   属架构级取舍，非模块内实现选择。
2. 撤销代价高（依赖方向/目录落点/对外契约） → **是（对外契约）**：环境变量名与两个作用域值
   是与桌面端跨仓库约定的对外契约，双方必须严格一致；目录名 `aixcodingDesktopModels` 同为契约。
3. 约束未来工作模式、后来者会问「为什么」 → **是**：为何用作用域值而非绝对路径、为何未知值
   回退不 fail-closed、为何桌面端仍双写，均需可追溯的决策快照。
4. 依赖上游非公开接口或行为 → **是**：两挂点依赖上游私有函数 `_default_user_dir()` /
   `_user_profiles_dir()`，已登记为 anchor（见登记表）。

**结论：出 ADR**（四项均命中，且 1/2/3 为决策级）。初始决策为
`ADR-model-profile-scope-dir--scope-env-contract.md`；PR #189 评审后按
`ADR-model-profile-scope-dir--write-isolated-fallback.md` 修订：变量名改
`AIXCODING_MODEL_PROFILES_SCOPE`、helper 落 kernel、读写分离降级（未知 scope 读回退/写拒绝，
显式非默认 scope helper 失效不回退共享目录）。旧 ADR 已标被取代，新 ADR 已由责任人签认
（2026-12-17）。
