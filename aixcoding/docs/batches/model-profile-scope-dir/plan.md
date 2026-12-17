# 计划：模型配置目录作用域隔离（model-profile-scope-dir）

> AI 每次接手先读本文件；状态随实施更新。

## 状态

- 阶段：PR #189 评审后修复完成（读写分离降级、env 改名 `AIXCODING_MODEL_PROFILES_SCOPE`、
  helper 移 kernel、新增 ADR），待责任人签认新 ADR 后推送复审
  （原 design / 旧 ADR 已于 2026-12-17 签认；新 ADR 状态为草案，AI 不代填）
- 责任人签认：design.md 已确认；旧 ADR 已标被取代；新 ADR
  `model-profile-scope-dir--write-isolated-fallback` 待本人签认
- 硬约束（责任人 2026-12-17）：作用域只切 model 三面目录，session/skill/agent/settings/trajectory/
  `.aixcoding*` 目录位置一律不变，并由隔离断言（AC6）钉死
- 硬约束（责任人 2026-12-17）：作用域只切 model 三面目录，session/skill/agent/settings/trajectory/
  `.aixcoding*` 目录位置一律不变，并由隔离断言（AC6）钉死

## 任务清单

- [x] 评估上游改动量与归属（registry/serializer 上游，catalog 定制）
- [x] 起草 design.md（草案）
- [x] 起草 ADR `model-profile-scope-dir--scope-env-contract`（草案）
- [x] 起草 requirements.md / test-plan.md（含隔离断言 AC6）
- [x] 责任人审阅并签认 design.md + ADR（2026-12-17）
- [x] 实施：新增 `paths.py` → 改 `catalog.py` → 改两处上游函数体（带 R3 marker）
- [x] 写 `aixcoding/tests/models/` 行为锚定测试（含隔离断言，10 passed）
- [x] 验证：定制套件 1817 passed（7 环境性失败，见 verification.md）+ 上游 model 261 passed +
      TUI 18 passed + `gen_customizations.py --strict` + 两个 ruff 命令 + `check_docs.py`（全 OK）
- [x] 双 AI 自审审核结论收到（第二 AI），产出 `self-review.md`（草案，待责任人签认）
- [x] 处置审核 2 blocker：R2 标题改为门禁识别字面串（`check_r2_diff: OK`）；补 self-review.md
- [x] 处置小问题：测试名对齐、serializer 降级覆盖、warning 去重、verification 过期记录清理
- [x] 责任人本人签认 `self-review.md`（2026-12-17，施利利/已确认/GLM-5.4）；
  `check_docs.py --closure` 归零
- [x] 跨仓目录一致性裁决（2026-12-17）：桌面端按作用域写入 `aixcodingDesktopModels/` **由桌面端保证**
- [x] PR #189 Peer Review 后修复：未知 scope/helper 失效读写分离降级（读回退、写拒绝不落共享
      models；显式非默认 scope helper 失效不回退）；补共享 `models` 零修改故障注入测试；
      env 改名 `AIXCODING_MODEL_PROFILES_SCOPE`；helper 移至 `kernel/aixcoding/model_paths.py`；
      新增 ADR（草案待签）；同步 design/requirements/test-plan/verification/self-review
- [ ] 责任人签认新 ADR `model-profile-scope-dir--write-isolated-fallback`（草案→已确认）
- [ ] 推送 PR #189 增量并请评审复审

## 续接入口

从「提 PR」开始：代码 + 已签认文档（design / ADR / self-review）+ 变更导览同一 PR。
上游改动严格按 design 的 R2 清单 2 项执行，不得扩大。
