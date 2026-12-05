# 进度账本（每任务一行，≤120 字）

| 任务ID | 状态 | commit | 审计结果 | 遗留 BLOCKED/裁决 |
|---|---|---|---|---|
| T-000 | done | 53ffcdf…dac235d（本地 6 commit，未推送：PAT 缺 workflow scope） | dev 12/0/16 exit 0；self-test 39 单元 | 推送待 token 修复 |
| T-001 | done | f91b8d6（backend 组） | dev 13/0/15 exit 0；7 passed；line 98.74%≥80%；C-27 48 依赖；reviewer 通过 | 无 |
| T-002 | done | 8f0eee6（docs）+6ed71e8（audit） | dev 13/0/15 exit 0；C-06 PASS(94 对)；G-01~G-09 全闭环 | C-04/07/08 待 W3 产物；§8.6 重算另立 audit 任务 |
| W1 底座 | 待开工 | - | - | 下波任务包另起新会话（auth/ConfigService/repositories/events） |
