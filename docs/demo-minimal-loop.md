# 演示最小闭环（2026 寒假演示草案）

> 状态：**草案，待用户批准**（2026-12-07）。目的：确定寒假演示至少走通的路径与砍功能顺序；不替代 brief/phase2 契约。冲突时以 brief v0.3、phase2 v1.5、governance v1.4 为准。

## 1. 目标与边界

- 单机 Docker Compose；1 管理员 + 1 教师 + 1 学生、单班单场景。
- 场景仅 `web_attack` 内置种子；`log_analysis` 不进演示。
- LLM 允许 DeepSeek 或 mock；tutor/reporter 可降级，但不得泄题、不得绕过 DataSanitizer/PolicyGuard。
- **演示范围默认只含 P0 主链路；P1 功能默认不做**；进度超前时由用户批准后再拉回，未批准不得自行纳入。

## 2. 演示主链路（逐步骤验收）

| # | 角色 | 动作 | US | phase2 契约 |
|---|---|---|---|---|
| 1 | 管理员 | 建教师/学生账号，设初始密码 | US-017 | `POST /admin/users` |
| 2 | 教师 | 建班、导入学生、布置 web_attack（含截止/次数） | US-011 | `/classes`、`/classes/{id}/members`、`/classes/{id}/assignments` |
| 3 | 学生 | 登录，仅看到本班已布置场景 | US-001 | `POST /auth/login`、`GET /scenarios` |
| 4 | 学生 | 开始场景 → 沙箱 provisioning → ready | US-002/US-019/US-020 | `POST /sessions`；SSE `sandbox.ready` |
| 5 | 学生 | 网页终端操作 → 提交 flag | US-003 | WS 终端；flag 提交；`flag.captured` |
| 6 | 学生 | 提问 → 获得分级提示 | US-004 | tutor + PolicyGuard + DataSanitizer |
| 7 | 学生 | 结束场景 → 评估卡（实战分 + 三维待评） | US-007/US-026 | `POST /sessions/{id}/end`；评估任务 |
| 8 | 学生 | 报告草稿 → 补充并确认 | US-008/US-027 | reporter；`report=student_confirmed` |
| 9 | 教师 | 三维人工分 → 审阅/归档 | US-013/US-014 | `teacher-review`、报告状态机 |
| 10 | 教师 | 导出班级 CSV | US-015 | `GET /classes/{id}/grades.csv` |

**演示验收**：上述 1–10 在一次连续运行中走通；SSE 事件可见；flag 证据入评估；实战分可复现；报告确认后教师可评；CSV 可下载。

## 3. 砍功能顺序（先砍后留）

| 顺序 | 砍除项 | 依据 |
|---|---|---|
| 1 | US-010 日志分析场景、US-005 推演板、US-006 代码辅助、US-016 PolicyGuard 记录页、US-018 场景注册/配额管理页、US-024 推演智能体、US-025 coder | 均为 P1，不在主链路 |
| 2 | US-012 班级看板（降为简单列表）、US-022 Elo/掌握度（只展示不计算或砍）、US-009 断线重连 UI（保留 TTL 回收）、US-028 网关降级（保留 fail-closed stub）、US-004 提示（保留单级或关闭） | P0 但非演示关键；砍后需在演示脚本中隐藏入口 |
| 3 | 前端 Recharts 图表、管理控制台完整页、多班级/多教师、SSE 重连 UI | 非主链路展示项 |

**不可砍**：US-001/002/003/007/008/011/013/014/015/017/019/020/021/026/027，以及安全红线（DataSanitizer、PolicyGuard、flag、网络隔离、鉴权、DB 最小权限）。

## 4. 演示前门槛

1. `python scripts/contract_audit.py --mode release` exit 0（P0 NI 清零或按 §4.1 书面豁免）。
2. 沙箱异常三件套有测试：启动超时、心跳回收、重启对账。
3. mock LLM 离线路径实测；tutor/reporter 降级不泄题。
4. 演示脚本彩排一次，记录每步截图/日志。

### 4.1 release 豁免策略

- 仅 **NOT_IMPLEMENTED（NI）** 项可豁免，且对应功能必须已列入 §3 砍除清单；**FAIL 不得豁免**。
- 安全类检查**不得豁免**：C-25、C-26，以及 flag、DataSanitizer、网络隔离的负向测试。
- 每项豁免按 governance §8.7 记录：编号、理由、签字人、到期日（= 演示日）；口头放行无效。

### 4.2 可演示检查点

- **W3 末**：检查十步主链路当前能走到第几步，记录到 PROGRESS.md。
- **W5 末**：再次检查十步主链路，确认演示前缺口清单与豁免清单。
- 两次检查均只如实记录，不以未达步骤宣称“可演示”。

## 5. 待用户决策

1. 砍功能顺序是否认可？是否有必须保留的 P1 项？
2. §4.1 豁免策略与 §4.2 检查点是否认可？
