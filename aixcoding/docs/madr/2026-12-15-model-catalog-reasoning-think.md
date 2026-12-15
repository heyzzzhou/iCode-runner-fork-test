# 模型目录 reasoning 落盘为 extra_body.think

- 决定人：施利利
- 背景：模型目录同步原按 `catalog-field-mapping` 批次裁决 A 明确丢弃 `completionOptions.reasoning`；2026-12-15 责任人提出新需求，参照落盘形态 `chat_options: '{"extra_body":{"think":true}}'` 与服务端模型请求列表的 `completionOptions.reasoning: true` 字段，要求 iCode 把该字段落盘为 `chat_options`（`think` 为所接 OpenAI 兼容网关识别的思考开关字段，不带 `extra_headers`）。
- 决定：`translate_models_payload()` 仅在 `completionOptions.reasoning` 为字面 `true` 时写入 `chat_options = '{"extra_body":{"think":true}}'`；`false`、缺失或非布尔值不写；用户自管 profile 不受影响。
- 否决项：沿用 `catalog-field-mapping` 裁决 A（明确丢弃）——新需求要求开启思考，丢弃不再满足业务。
- 详证：PR #184（`src/chrys/service/aixcoding/models/catalog.py`、`aixcoding/tests/catalog/test_catalog_sync.py`、`aixcoding/mock/model_catalog/README.md`）
