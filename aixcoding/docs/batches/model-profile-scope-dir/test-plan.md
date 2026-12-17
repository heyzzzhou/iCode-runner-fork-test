# 测试方案：模型配置目录作用域隔离（model-profile-scope-dir）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

层级：定制包单元测试为主（`aixcoding/tests/models/test_model_profile_scope_paths.py`），
落点为定制测试目录，不新增第三方依赖。

测试对象：

- `src/chrys/kernel/aixcoding/model_scope.py::default_fallback_dir()` —— scope 契约与默认回退判定。
- `src/chrys/kernel/aixcoding/model_paths.py::read_model_profiles_dir()` / `write_model_profiles_dir()`
  —— 读写分离的目录解析核心与 `ModelProfileScopeError`。
- 两处上游挂点（`registry::_default_user_dir` 读、`serializer::_user_profiles_dir` 写）、
  `catalog::catalog_directory()` / `catalog_write_directory()` / `apply_catalog()` ——
  委托是否生效、降级与 state 目录是否安全。

**行为锚定（DEVELOPMENT.md §5）**：上游锚点 `get_platform()` 不被 mock；目录解析断言走真实
platform 单例，用 `dataclasses.replace` 把 `config_dir` 重定向到临时沙箱，断言实际解析出的路径。
helper 内的 `os.environ` 用 monkeypatch 设值/清值。mock 仅允许用于锚点之外的协作对象。

## 覆盖矩阵

| 验收标准 | 测试入口（文件::用例） | 类型 |
|---|---|---|
| AC1 `aixcodingDesktop` → 独立目录 | `test_model_profile_scope_paths.py::test_scope_desktop_dir` | 单元 |
| AC1 三消费点同目录（读/写/同步） | `test_model_profile_scope_paths.py::test_all_consumers_share_dir` | 行为锚定 |
| AC2 未设置 → `models` | `test_model_profile_scope_paths.py::test_scope_unset_defaults_to_models` | 单元 |
| AC2 `icoding` → `models` | `test_model_profile_scope_paths.py::test_scope_icoding_dir` | 单元 |
| AC3 未知值 warning + 读回退 | `test_model_profile_scope_paths.py::test_unknown_scope_warns_and_falls_back_on_read` | 单元 |
| AC3 未知值读不抛错/写拒绝 | `test_model_profile_scope_paths.py::test_unknown_scope_no_exception_on_read` | 单元 |
| AC3+AC8 未知值写/删/同步拒绝且共享目录零修改 | `test_model_profile_scope_paths.py::test_unknown_scope_write_refused_and_shared_dir_untouched` | 行为锚定 |
| AC4 state 与 profile 同目录 | `test_model_profile_scope_paths.py::test_catalog_state_inside_profile_dir` | 行为锚定 |
| AC5 默认作用域 helper import 失败回退 | `test_model_profile_scope_paths.py::test_hook_falls_back_on_import_error_for_default_scope` | 行为锚定 |
| AC5 显式桌面作用域 import 失败不回退 | `test_model_profile_scope_paths.py::test_hook_does_not_fall_back_on_import_error_for_desktop_scope` | 行为锚定 |
| AC5 默认作用域 helper 抛错回退 | `test_model_profile_scope_paths.py::test_upstream_hook_falls_back_when_helper_fails_for_default_scope` | 行为锚定 |
| AC5 显式桌面作用域 helper 抛错不回退 | `test_model_profile_scope_paths.py::test_upstream_hook_raises_when_helper_fails_for_desktop_scope` | 行为锚定 |
| AC6 隔离：其它能力目录不变 | `test_model_profile_scope_paths.py::test_other_capability_dirs_unchanged` | 行为锚定 |
| AC7 不 mock 锚点本身 | 全组测试统一形态（monkeypatch env + `dataclasses.replace` platform） | 单元 |
| 变量名契约 | `test_model_profile_scope_paths.py::test_scope_env_name` | 单元 |
| scope 契约：默认回退判定（仅默认 scope 返回目录） | `test_model_profile_scope_paths.py::test_default_fallback_dir_only_for_default_scope` | 单元 |
| catalog 读侧降级与上游 hook 边界一致 | `test_model_profile_scope_paths.py::test_catalog_consumer_fallback_matches_upstream_hooks` | 行为锚定 |
| `apply_catalog` 读写分叉时 previous state 取自写侧 | `test_model_profile_scope_paths.py::test_apply_catalog_reads_previous_state_from_write_directory` | 行为锚定 |
| 真实 `apply_catalog` 入口在 helper import 失败：默认 scope 回退写、显式/未知 scope 转 `ModelCatalogError` 且共享目录零变化 | `test_model_profile_scope_paths.py::test_apply_catalog_import_failure_degrades_only_for_default_scope` | 行为锚定 |

**AC6 隔离断言细化**（逐项断言作用域设置前后解析结果逐字一致）：

- session 根：`config/settings.py` 的 `default_session_root_dir()` / `resolve_sessions_dir()`
- agent profile 目录：`service/profiles/agents/registry.py::_default_user_dir()` 与
  `agents/serializer.py::_user_profiles_dir()`
- skill 根：`service/aixcoding/skill_paths.py` 的 `user_aixcoding_dir()` / 相关根
- `settings.yaml`：`config/user_settings.py::user_settings_path()`
- trajectory key：`config_dir`（`get_platform().config_dir`）本身未被改写

## 异常与降级路径

- 环境变量设为未知值 / 空串 / 大小写变体：warning（每进程同值一次、双卷）后**读侧**回退
  `models`；**写/删/同步侧**抛 `ModelProfileScopeError`（catalog 转 `ModelCatalogError`），
  不落共享目录、进程不退出。
- helper 不可用（import error / 抛错）：
  - 默认作用域（未设置/`icoding`）：两处上游挂点回退 `config_dir / "models"`，断言无异常、
    旧数据可读；
  - 显式非默认作用域（如 `aixcodingDesktop`）：两处挂点与 `save_profile`/`delete_profile`/
    `apply_catalog` 当前操作失败，**不得**回退/写入共享 `models`。
- 故障注入断言（blocker 级）：未知 scope、import 失败、helper 抛错时，共享 `models` 目录既有
  文件内容逐字节不变、无新增文件/state、无删除。
- `config_dir` 为符号链接：helper 用 `get_platform().config_dir`（已是 real_path 结果）拼目录，
  不引入新的路径规范化逻辑，遵循上游既有语义。
- 隔离红线：任何其它能力目录在作用域切换后发生漂移，测试必须红——这是本批 blocker 级断言。

## 手工验证步骤（若需）

```bash
uv run pytest aixcoding/tests/models/test_model_profile_scope_paths.py -n0
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_docs.py
```

结果记入 `verification.md`。
