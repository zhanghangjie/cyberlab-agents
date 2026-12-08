# 进度账本（每任务一行，≤120 字）

| 任务ID | 状态 | commit | 审计结果 | 遗留 BLOCKED/裁决 |
|---|---|---|---|---|
| T-000 | done | 53ffcdf…dac235d（2026-12-05 已随 W0 全量推送） | dev 12/0/16 exit 0；self-test 39 单元 | 无（CI 七门全绿） |
| T-001 | done | f91b8d6（backend 组） | dev 13/0/15 exit 0；7 passed；line 98.74%≥80%；C-27 48 依赖；reviewer 通过 | 无 |
| T-002 | done | 8f0eee6（docs）+6ed71e8（audit） | dev 13/0/15 exit 0；C-06 PASS(94 对)；G-01~G-09 全闭环 | C-04/07/08 待 W3 产物；§8.6 重算另立 audit 任务 |
| T-003 | done（PR #2 已合并） | 46192b2（squash） | phase2 v1.5+US-001 回写；self-test exit 0；dev 13/0/15 exit 0；C-12 PASS(30 码)/C-14 PASS(58 码) | R-012~R-014 已固化；C-19/C-18 两 audit 任务待立 |
| T-004 | done（PR #3 已合并） | 6b0fe1e（squash） | import-boundary 补 fetch-depth: 0；PR #3 七门全绿 | 无 |
| T-005 | done（临时 PR 已关闭） | PR #4/#5/#6/#7 | path-guard 负向：builder→docs、docs→scripts、feat→docker 均 FAIL；正向 docs→docs PASS | 无；临时分支已删除 |
| T-006 | done（T07a #16 + T07b #18） | 0171833 + 6777f1d（squash） | T07a 457 行/T07b 573 行；21 passed/98.74%；C-18 PASS 58；dev 14/0/14；reviewer major 3→0 | R-019；tests/contract 另立 T-007 |
| T-007 | done（audit #19 + ops #20） | 74ce02c（squash） | tests/contract 12 passed；静态审计未改 exit 0；600 行；contract-db-tests job 八门绿 | ops #20 合并后把 job 加入 required checks |
| W1-T05 | done（PR #23 已合并） | 1e71848（squash） | 27 passed；line 98.87%；dev 14/0/14 exit 0；C-18 PASS 58；reviewer 无 blocker/major | T01/T09 日志脱敏后续；username 规则见 R-021 |
| R-021 docs | done（PR #25 已合并） | 0ab7aa9 | phase2 v1.7 + 任务包；dev 14/0/14 exit 0；backend 27 passed/98.87% | R-021/R-022/R-023；存量字母夹具仅登记 |
| W1-T04a | done（PR #29 已合并） | 6ac3b2b（squash） | 32 passed；line 97.46%；dev 14/0/14；C-24 PASS；reviewer 无 blocker/major（5 minor/nit） | GAP-01 转入 T04c；T04b 推迟 W2 |
| W1-T04c | done（PR #31 已合并） | c166f5f（squash） | 37 passed；line 98.60%；dev 14/0/14；C-24 PASS；reviewer 通过（GAP-T04c-02 P3） | GAP-T04c-02 列为 T04b W2 必修 |
| W1 底座 | T04a/T04c 已合并；A03 执行中；T04b 推迟 W2 | - | T04a 290 行/32 passed；T04c 95 行/37 passed/98.60%；审计均 14/0/14 | **ConfigService 尚无热加载，W1 内配置变更需重启，不得宣称完成**；A03 完成前 C-01/C-02/C-24 不可靠；C-18 仅无多授权；T03 条件待 Preflight |
| 流程-3 | done（2026-12-05 用户回报通过） | - | - | 无 |
| R-002 复核 | done（用户复核通过） | - | - | CI Actions SHA 出处已确认；R-007 负向验证已完成（见 T-005） |

> 教训（2026-12-07）：CI/工作流变更必须用 PR 路径验证，不能以 main 推送或本地脚本结果代替；import-boundary 缺 fetch-depth 仅在 PR 暴露（PR #3 修复，commit 6b0fe1e）。

> 教训（2026-12-07）：builder 须在 Preflight 给出 diff 估算，做到 80% 时自检；超 600 行必须停下拆分，不得做完再拆（T07 实测 886 行，返工为 T07a/T07b）。

> 试点 T07 四项检查（2026-12-07）：Preflight 1 次/422s；会商 3 次/累计 16m51s；reviewer major 3→0；审计 13→14 PASS / 15→14 NI；C-18 PASS 58 条。

> 波次成本（W1 至今，子代理实测）：T05+T07 1,505,527 / 668 tools / 78.6 min；username architect 304,268 / 92 / 11.3 min；T04 Preflight 99,717 / 41 / 2.9 min；T04 首次 Execute 185,427 / 94 / 12.8 min；T04a Execute 213,386 / 19 / 3.1 min；T04a reviewer 129,518 / 47 / 4.2 min；T04c Execute 82,436 / 67 / 4.2 min；T04c reviewer 85,218 / 24 / 2.7 min。合计 **2,605,497 tokens / 1,052 tools / 119.9 min**。主 Agent 开销按 25–30% 估算约 0.65–0.78M，总计约 **3.26–3.39M** tokens。

> 许可证复核（2026-12-08）：PyJWT 2.15.1、argon2-cffi 25.1.0、argon2-cffi-bindings 26.2.0 的 License-Expression 均为 MIT（.venv dist-info）。

> T04 Preflight 读取清单（2026-12-08，约 2,250 行）：任务包 292；phase2 495（§2.2/§2.6/§3.8/§5.4/§5.13/§2.3.2 等）；governance 336；决策日志 ≈20；仓储/模型/session/main_api/0002/conftest/T05 测试 ≈1,007；grep 片段 ≈90。用量 99,717 tokens / 41 tools / 175.2s。

> T04 实际用量（2026-12-08）：Preflight 99,717 tokens / 41 tools / 175.2s；首次 Execute（577 行，BLOCKED 后拆分）185,427 / 94 / 770.6s；T04a Execute 213,386 / 19 / 188.1s；reviewer 129,518 / 47 / 254.3s；合计 628,048 / 201 / 1,388.2s（不含主 Agent 与 T04b）。T04a Execute 的 213k 主因是同一 builder 会话累积上下文（含废弃 577 行实现），本轮未 checkout 大文件；今后废弃分支只取片段、新任务用新会话。GAP-01 为 lifespan 注入测试，按 R-026 转入 T04c。

> W1 剩余估算（R-026，子代理 tokens，含 Preflight/Execute/reviewer，不含主 Agent）：T04c 120–180k；A03 150–200k；T01 500–650k；T06 250–300k；T02 280–350k；T09 150–200k；A01/A02 200–300k；OPS-W1-01 100–150k；合计约 1.75–2.33M；含主 Agent 约 2.2–3.0M。T04b 推迟 W2，不计入 W1；T01 起新增 username 夹具一律数字字符串。

> 模型确认（2026-12-08）：builder 与 code-reviewer 均 deepseek-flash[1m]（agent frontmatter 无 `model:`，继承 `CLAUDE_CODE_SUBAGENT_MODEL`）。

> T04c 实际用量（R-026，机械任务合并 Preflight/Execute）：Execute 82,436 tokens / 67 tools / 252.5s；reviewer 85,218 / 24 / 163.3s；合计 **167,654 / 91 / 415.8s**。对照 T04a 分开模式（99,717 + 213,386 + 129,518 = 442,621 / 112 / 607.7s）：tokens −62.1%、tools −18.8%、时间 −31.6%；任务复杂度不同，仅作流程参考。

> 每 diff 行 tokens（R-027）：T04a 442,621 / 290 = **1,526 tokens/行**；T04c 167,654 / 95 = **1,765 tokens/行**。机械合并仅限小、机械、无 P0/P1 任务，不得据 62% 外推到其他任务。

> T04b 前已知残余（R-027）：`_connect` 在 `asyncpg.connect` 成功后 `set_type_codec` 失败时连接对象未关闭；异常文本仅含 `schema.typename`/内部提示，不含 DSN、密码或配置值；W1 可达但仅资源泄漏，不新增 T04d；T04b 必修 GAP-T04c-02。

> 教训（2026-12-08）：T07 886/600、T04 577/350，两次均在完成后才发现超预算；R-025 改为每完成一个文件运行 `git diff --stat`，累计 80% 立即停下报告。

## docs 待修清单（攒批，下一次 docs PR）
- [ ] T04b 必修 GAP-T04c-02：`_connect` 在 `set_type_codec` 失败时关闭连接并抛出，补负向测试，修正 `start()` docstring 过宽表述
- [ ] T04b 推迟 W2：必须排在 W2 admin PUT / `system.config_updated` 发射任务之前；W1 内配置变更需重启，不得宣称 ConfigService 完成
- [ ] phase2 下一升版批次：R-024 Q1/Q2/Q4/Q5/Q6 契约语义（ConfigService 接口/失败语义/CONFIG_SPEC/LISTEN）
- [ ] 任务包 L28/L108：T01/T04 顺序与 depends_on 陈旧（按 R-023⑧/R-024 Q3）
- [ ] 41 键类型与取值范围表（供 W2 PUT 与 INVALID_CONFIG_VALUE）
- [ ] 存量字母 username 夹具迁移（T01/T09 时按数字字符串替换，不阻塞 T04）
- [ ] `docs/tasks/W1-task-package.md` 头部“未进入 Preflight”过时
- [ ] phase2 模块图 `common/db` 与现状 `cyberlab/db`（models/session）并存说明
- [ ] `.env.example` 指向 `postgres`，测试需 `cyberlab_test` 的说明
- [ ] R-015 前端测试栈 phase2 §1.3 增补
- [ ] T05 范围（EventsRepository 移 T03、仅 users/system_config）写入任务包
