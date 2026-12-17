# 测试方案：模型配置目录作用域隔离（model-profile-scope-dir）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

层级：定制包单元测试为主（`aixcoding/tests/models/test_model_profile_scope_paths.py`），
落点为定制测试目录，不新增第三方依赖。

测试对象：

- `src/chrys/service/aixcoding/models/paths.py::model_profiles_dir()` —— 目录解析核心。
- 两处上游挂点（`registry::_default_user_dir`、`serializer::_user_profiles_dir`）与
  `catalog::catalog_directory()` —— 委托是否生效、降级是否回退。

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
| AC3 未知值 warning 回退 | `test_model_profile_scope_paths.py::test_unknown_scope_warns_and_falls_back` | 单元 |
| AC4 state 与 profile 同目录 | `test_model_profile_scope_paths.py::test_catalog_state_inside_profile_dir` | 行为锚定 |
| AC5 上游挂点降级回退 | `test_model_profile_scope_paths.py::test_upstream_hook_falls_back_when_helper_fails` | 行为锚定 |
| AC5 helper import 失败降级 | `test_model_profile_scope_paths.py::test_hook_falls_back_on_import_error` | 行为锚定 |
| AC6 隔离：其它能力目录不变 | `test_model_profile_scope_paths.py::test_other_capability_dirs_unchanged` | 行为锚定 |
| AC7 不 mock 锚点本身 | 全组测试统一形态（monkeypatch env + `dataclasses.replace` platform） | 单元 |

**AC6 隔离断言细化**（逐项断言作用域设置前后解析结果逐字一致）：

- session 根：`config/settings.py` 的 `default_session_root_dir()` / `resolve_sessions_dir()`
- agent profile 目录：`service/profiles/agents/registry.py::_default_user_dir()` 与
  `agents/serializer.py::_user_profiles_dir()`
- skill 根：`service/aixcoding/skill_paths.py` 的 `user_aixcoding_dir()` / 相关根
- `settings.yaml`：`config/user_settings.py::user_settings_path()`
- trajectory key：`config_dir`（`get_platform().config_dir`）本身未被改写

## 异常与降级路径

- 环境变量设为未知值 / 空串 / 大小写变体：一律 warning + 回退 `models`，不抛异常。
- helper 不可用（import error / 抛错）：两处上游挂点全吞错，回退 `config_dir / "models"`，
  断言主流程无异常、旧数据可读（宁缺毋错）。
- `config_dir` 为符号链接：helper 用 `get_platform().config_dir`（已是 real_path 结果）拼目录，
  不引入新的路径规范化逻辑，遵循上游既有语义。
- 隔离红线：任何其它能力目录在作用域切换后发生漂移，测试必须红——这是本批 blocker 级断言。

## 手工验证步骤（若需）

```bash
uv run pytest aixcoding/tests/models/test_model_profile_scope_paths.py -n0
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_docs.py
```

结果记入 `verification.md`（本批尚未实施，待实作后填）。
