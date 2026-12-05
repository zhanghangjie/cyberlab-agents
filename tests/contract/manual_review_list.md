# 复杂类型人工审查清单（C-10）

> 依据：docs/development-governance.md §8.3 C-10。凡无法被契约审计自动解析的复杂类型（Record/dict/JSONB 无 schema）必须在此登记并经人工审查签署；未登记的复杂类型字段将导致审计 FAIL。
> 维护：audit-maintainer；变更走 `audit/*` PR + 用户批准。

| 字段 | 所属声明 | 契约依据 | 审查结论 | 审查人 | 日期 |
|---|---|---|---|---|---|
| payload_json | EventView / events 表 | phase2 §3.8（禁止 flag/hidden 原文；生产/消费方按事件类型 schema） | 手工核验事件 payload 与 §3.8/§3.8.1 一致 | audit-maintainer | 2026-12-05 |
| public_spec | ScenarioView | phase2 §2.7 spec_json public 分区 | 五分区可见性裁剪由服务端执行，前端只收 public | audit-maintainer | 2026-12-05 |
| spec_json | scenarios 表 | phase2 §2.7（五分区 JSON Schema） | Schema 校验在场景注册时执行 | audit-maintainer | 2026-12-05 |
| score_summary | SessionView / sessions 表 | phase2 §2.2 | 只读摘要，与 evaluations 快照一致 | audit-maintainer | 2026-12-05 |
| detail_json | PolicyEventView / policy_events 表 | phase2 §5.3（只存脱敏摘要） | 禁存原始输入；学生侧不可见 | audit-maintainer | 2026-12-05 |
| result | AgentTaskView | phase2 §2.2 agent_tasks.output_json | 结构由 task_kind 决定，禁止 flag/hidden | audit-maintainer | 2026-12-05 |
| result_json | SimStepView / sim_steps 表 | phase2 §2.2 | 学生可见结果按 visibility 裁剪 | audit-maintainer | 2026-12-05 |
| details | ApiError | phase2 §3.2 错误码表 | 无 PII/敏感信息 | audit-maintainer | 2026-12-05 |
| weights_used | PracticalBreakdown | phase2 §5.9.1 | 键为分量名，值来自 system_config 快照 | audit-maintainer | 2026-12-05 |

审查签署规则：每个字段必须标注审查结论、审查人、日期；新增复杂类型字段时同步登记，未登记即 C-10 FAIL。
本清单首版由 audit-maintainer 起草（2026-12-05，用户授权完善审计脚本的范围），**最终批准以用户验收为准**；后续变更走 `audit/*` PR + 用户批准。

审查签署规则：每个字段必须标注审查结论、审查人、日期；新增复杂类型字段时同步登记，未登记即 C-10 FAIL。
