# W3 首批作业与会话准入

基线 42ede78，brief v0.4、phase2 v1.22.1（P）、治理 §2.2.1 与 §2.6，R-045/046。US-001/002/009/010/011。本包不授权部署。允许技能为空。

## 已有依据的执行范围

| 阶段 | 允许路径与增删估算 | 上限 / 停点 | 可验收结果 |
|---|---|---|---|
| 记录 | docs/contract-review-decision-log.md 10，docs/tasks/W3-00-runtime-ADR.md 24，本文件 20，docs/progress/PROGRESS.md 1 | 140 / 112 | 五项裁决、运行时边界、业务范围归档 |
| A1 | backend/src/cyberlab/common/db/repositories/classes.py 50，backend/tests/integration/test_assignments.py 105 | 240 / 192 | 本班教师查询。实际在任且启用，跨班、未知、撤权一致拒绝。状态与场景过滤、分页不能越权 |
| A2 | backend/src/cyberlab/common/db/repositories/sessions.py 60，backend/tests/integration/test_session_admission.py 170 | 320 / 256 | R-045 学生级锁、活动配额与历史编号。独立连接验证争位、回滚及存量不变 |

A1 与 A2 分别验证数据库行为，不发布不完整的 HTTP 路由。两个阶段均不自行决定学生可见性或新增事件。每文件核对差分，独立审查权限、并发和负测，dev 审计基线 20/0/8。最终以每个 PR 的检查为准。

独立决策包 W3-D1–D4 仅 docs/tasks/W3-admission-decision.md 约 32 行，预算 60，停点 48。涉及作业可见性、次数、写审计和会话去重。未决定时仅暂停依赖这些规则的公开入口。

## 组合退出条件

真实教师布置并激活，学生只能选择获授权的日志场景。管理员收紧配额后两个作业争一席，仅一个 202，另一个 429 带 Retry-After。独立连接核对持久状态、回滚、事件及撤权。预置数据、内部查询或模拟结果均不能单独宣称业务闭环。
