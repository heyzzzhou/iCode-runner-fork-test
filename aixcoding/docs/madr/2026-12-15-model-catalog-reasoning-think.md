# 模型目录 reasoning 落盘为 extra_body.think

- 决定人：施利利
- 背景：模型目录同步原按 `catalog-field-mapping` 批次的裁决丢弃 `completionOptions.reasoning`；新需求要求参考落盘格式，把服务端模型请求列表的 `reasoning` 字段落为 profile 的 `chat_options`（不带 `extra_headers`）。
- 决定：`translate_models_payload()` 仅在 `completionOptions.reasoning` 为字面 `true` 时写入 `chat_options = '{"extra_body":{"think":true}}'`；`false`、缺失或非布尔值不写；用户自管 profile 不受影响。
- 详证：本 PR（`src/chrys/service/aixcoding/models/catalog.py`、`aixcoding/tests/catalog/test_catalog_sync.py`、`aixcoding/mock/model_catalog/README.md`）
