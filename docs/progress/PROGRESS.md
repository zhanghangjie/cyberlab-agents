# 进度账本（每任务一行，≤120 字）

| 任务ID | 状态 | commit | 审计结果 | 遗留 BLOCKED/裁决 |
|---|---|---|---|---|
| T-000 | done | 53ffcdf…dac235d（2026-12-05 已随 W0 全量推送） | dev 12/0/16 exit 0；self-test 39 单元 | 无（CI 七门全绿） |
| T-001 | done | f91b8d6（backend 组） | dev 13/0/15 exit 0；7 passed；line 98.74%≥80%；C-27 48 依赖；reviewer 通过 | 无 |
| T-002 | done | 8f0eee6（docs）+6ed71e8（audit） | dev 13/0/15 exit 0；C-06 PASS(94 对)；G-01~G-09 全闭环 | C-04/07/08 待 W3 产物；§8.6 重算另立 audit 任务 |
| T-003 | done（本地已落盘，待 PR） | 未提交 | phase2 v1.5+US-001 回写；self-test exit 0；dev 13/0/15 exit 0；C-12 PASS(30 码)/C-14 PASS(58 码) | R-012~R-014 已固化；C-19/C-18 两 audit 任务待立 |
| W1 底座 | 契约已闭合，待任务包 | - | - | 代码未开工（auth/ConfigService 读/repositories/events/0003_grants）；admin system-config 与 ConfigService update 后置 W2 |
| 流程-3 | done（2026-12-05 用户回报通过） | - | - | 无 |
| R-002 复核 | done（用户复核通过） | - | - | CI Actions SHA 出处已确认；R-007 负向验证待执行 |
